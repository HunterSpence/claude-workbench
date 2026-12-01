# Read-only check for the Windows 11 kernel token leak. Changes nothing.
# Run: powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File diagnose.ps1
# Shows: Windows build and whether Microsoft's fix is in it, paged pool, the biggest kernel pool tags, the live
# ForegroundLockTimeout, and whether the TokenLeakFix workaround is installed. Last line = one summary to report.
if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') { "TOKENDIAG STOP lang=$($ExecutionContext.SessionState.LanguageMode)"; exit 2 }
if ([IntPtr]::Size -ne 8) { 'TOKENDIAG STOP 32-bit PowerShell: run the 64-bit powershell.exe'; exit 2 }
Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices;
public class TLFDiag {
  [DllImport("ntdll.dll")] static extern int NtQuerySystemInformation(int c, IntPtr b, int l, out int r);
  [DllImport("user32.dll", EntryPoint="SystemParametersInfo")] public static extern bool Get(uint a, uint b, ref uint c, uint d);
  public class Tag { public string Name; public long PagedBytes; public long PagedLive; public long NonPagedBytes; }
  // SystemPoolTagInformation (22): ULONG count, array at +8 of 40-byte SYSTEM_POOLTAG on x64.
  public static Tag[] Read() {
    int len = 1 << 20;
    while (true) {
      IntPtr b = Marshal.AllocHGlobal(len);
      try {
        int r; int st = NtQuerySystemInformation(22, b, len, out r);
        if (st == unchecked((int)0xC0000004)) { len = Math.Max(r, len * 2); continue; }
        if (st != 0) throw new Exception("NtQuerySystemInformation status 0x" + st.ToString("X8"));
        int n = Marshal.ReadInt32(b); Tag[] res = new Tag[n];
        for (int i = 0; i < n; i++) {
          IntPtr e = IntPtr.Add(b, 8 + i * 40); byte[] t = new byte[4]; Marshal.Copy(e, t, 0, 4);
          uint pa = (uint)Marshal.ReadInt32(e, 4), pf = (uint)Marshal.ReadInt32(e, 8);
          res[i] = new Tag { Name = System.Text.Encoding.ASCII.GetString(t), PagedLive = (long)(uint)(pa - pf),
                             PagedBytes = Marshal.ReadInt64(e, 16), NonPagedBytes = Marshal.ReadInt64(e, 32) };
        }
        return res;
      } finally { Marshal.FreeHGlobal(b); }
    }
  }
}
"@

$v = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$build = [int]$v.CurrentBuild; $ubr = [int]$v.UBR
# Microsoft's fix ships in KB5132057 (2026-11-19 preview, builds 26200.10075 / 26300.10075) and the updates after it,
# per Microsoft engineers on microsoft/terminal #20781. 24H2 (26100): none announced as of 2026-12-02.
$msfix = if ($build -in 26200, 26300) { if ($ubr -ge 10075) { 'yes' } else { 'no' } } elseif ($build -eq 26100) { 'none-announced' } else { 'unknown' }
$pool = (Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory).PoolPagedBytes / 1GB
$up = ((Get-Date) - (Get-CimInstance Win32_OperatingSystem).LastBootUpTime).TotalDays
$live = 'n/a'; $x = [uint32]1; if ([TLFDiag]::Get(0x2000, 0, [ref]$x, 0)) { $live = $x }
$startup = [Environment]::GetFolderPath('Startup')
$wa = if ($startup -and (Test-Path (Join-Path $startup 'TokenLeakFix.lnk'))) { 'yes' } else { 'no' }

Write-Host ("Windows {0} build {1}.{2} | Microsoft's fix in this build: {3}" -f $v.DisplayVersion, $build, $ubr, $msfix)
Write-Host ("Paged pool {0:N1} GB after {1:N1} days up | live ForegroundLockTimeout {2} | workaround installed: {3}" -f $pool, $up, $live, $wa)

$known = @{ Toke = 'security tokens: this leak when it is GBs and growing';SeAt = 'token attributes (same leak)'; SeTd = 'token data (same leak)'
            SeDt = 'token data (same leak)'
            Ntff = 'file system cache (normal)'; MmSt = 'memory manager (normal)'  # keys are case-insensitive: Ntff covers NtfF
            FMfn = 'filter manager names (normal)' }
try {
  $tags = [TLFDiag]::Read() | Sort-Object PagedBytes -Descending
  $toke = ($tags | Where-Object Name -ceq 'Toke' | Select-Object -First 1)
  Write-Host 'Biggest paged pool tags:'
  $tags | Select-Object -First 8 | ForEach-Object {
    Write-Host ("  {0}  {1,6:N2} GB  {2,10:N0} live  {3}" -f $_.Name, ($_.PagedBytes / 1GB), $_.PagedLive, $known[$_.Name.Trim()]) }
  $tokeGB = if ($toke) { '{0:N2}GB' -f ($toke.PagedBytes / 1GB) } else { '0GB' }
  $top = $tags[0].Name.Trim()
} catch { Write-Host "Pool tags unreadable here: $($_.Exception.Message)"; $tokeGB = 'n/a'; $top = 'n/a' }

"TOKENDIAG win={0}.{1} msfix={2} pool={3:N1}GB up={4:N1}d toke={5} top={6} live={7} workaround={8}" -f $build, $ubr, $msfix, $pool, $up, $tokeGB, $top, $live, $wa
