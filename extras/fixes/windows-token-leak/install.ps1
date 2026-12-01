# Token-leak fix, portable installer: no admin, no Python, per-user only.
# Run it in a NORMAL (not admin) Windows PowerShell 5.1: `powershell -NoProfile -File install.ps1`, or paste the whole file in.
# What it fixes: Windows 11 24H2/25H2 leaks a kernel security token for nearly every process start while the live
# ForegroundLockTimeout is non-zero, and Windows resets that live value at every sign-in (microsoft/terminal #20781,
# MSFT-64668009). Holding it at 0 cut the leak by about 80-90% where it was measured. Side effect: apps can take focus without
# flashing in the taskbar first. Already-leaked memory comes back only with a reboot.
# Uninstall: delete the Startup shortcut "TokenLeakFix" and %LOCALAPPDATA%\TokenLeakFix, then sign out and back in
# (Windows restores its own value at sign-in).

$TLF_Dir     = Join-Path $env:LOCALAPPDATA 'TokenLeakFix'
$TLF_Startup = [Environment]::GetFolderPath('Startup')

& {
  # 1. Respect the machine's rules: stop if company policy blocks what this needs; never route around it.
  if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
    Write-Host "STOP: PowerShell runs in $($ExecutionContext.SessionState.LanguageMode) here (company lockdown). This fix needs IT." -ForegroundColor Yellow; return }
  # Any scope someone set on purpose (Group Policy, or machine/user set directly) to Restricted/AllSigned = stop.
  $set = @('MachinePolicy','UserPolicy','LocalMachine','CurrentUser') | ForEach-Object { "$_=$(Get-ExecutionPolicy -Scope $_)" }
  if ($set -match '=(Restricted|AllSigned)$') {
    Write-Host "STOP: script execution is locked here ($($set -join ', ')). A startup script would be blocked; ask IT instead (cite microsoft/terminal #20781)." -ForegroundColor Yellow; return }

  $v = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
  $pp = (Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory).PoolPagedBytes / 1GB
  Write-Host ("Windows {0} build {1}.{2} | paged pool now {3:N1} GB" -f $v.DisplayVersion, $v.CurrentBuild, $v.UBR, $pp)

  # 2. The fix script: hold the live value at 0, retrying through the sign-in window, then re-check once at the end.
  New-Item -ItemType Directory -Force $TLF_Dir | Out-Null
@'
param([int]$Window = 300)
$log = Join-Path $PSScriptRoot 'log.txt'
Add-Type -Name U -Namespace TLF -MemberDefinition @"
[DllImport("user32.dll")] public static extern bool SystemParametersInfo(uint a, uint b, System.IntPtr c, uint d);
[DllImport("user32.dll", EntryPoint="SystemParametersInfo")] public static extern bool Get(uint a, uint b, ref uint c, uint d);
[DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, System.UIntPtr e);
"@
function Live { $x = [uint32]1; [void][TLF.U]::Get(0x2000, 0, [ref]$x, 0); $x }
function TrySet {
  if ([TLF.U]::SystemParametersInfo(0x2001, 0, [IntPtr]::Zero, 3)) { return 'direct' }
  # refused (no foreground rights): one Alt tap makes this process the last-input owner, then retry
  [TLF.U]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero); [TLF.U]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
  if ([TLF.U]::SystemParametersInfo(0x2001, 0, [IntPtr]::Zero, 3)) { return 'alt-tap' }
  ''
}
$before = Live; $how = @(); $t0 = Get-Date
while ($true) {
  if ((Live) -ne 0) { $r = TrySet; if ($r) { $how += $r } }
  if ((Live) -eq 0 -or ((Get-Date) - $t0).TotalSeconds -ge $Window) { break }
  Start-Sleep -Seconds 10
}
if ($Window -gt 0) {
  $left = $Window - ((Get-Date) - $t0).TotalSeconds
  if ($left -gt 0) { Start-Sleep -Seconds ([int]$left) }
  if ((Live) -ne 0) { $r = TrySet; if ($r) { $how += "late-$r" } }
}
$after = Live
$via = if ($after -ne 0) { 'REFUSED' } elseif ($how) { $how -join '+' } else { 'already-0' }
Add-Content $log ("{0:yyyy-MM-dd HH:mm:ss} window={1}s before={2} after={3} via={4}" -f (Get-Date), $Window, $before, $after, $via)
'@ | Set-Content -Path (Join-Path $TLF_Dir 'fix.ps1') -Encoding UTF8

  # 3. Run it at every sign-in from the user's own Startup folder (no admin, no scheduled task).
  $ps  = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
  $arg = '-NoProfile -WindowStyle Hidden -ExecutionPolicy RemoteSigned -File "{0}"' -f (Join-Path $TLF_Dir 'fix.ps1')
  $lnk = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $TLF_Startup 'TokenLeakFix.lnk'))
  $lnk.TargetPath = $ps; $lnk.Arguments = $arg; $lnk.WindowStyle = 7; $lnk.Description = 'Holds ForegroundLockTimeout at 0 (Windows token leak)'; $lnk.Save()

  # 4. Self-test: launch it exactly the way sign-in will (one quick pass), then read its log line.
  Start-Process -FilePath $ps -ArgumentList ($arg + ' -Window 0') -WindowStyle Hidden -Wait
  $last = Get-Content (Join-Path $TLF_Dir 'log.txt') -Tail 1 -ErrorAction SilentlyContinue
  if ($last -match 'after=0 ') { Write-Host "INSTALLED and working now: $last" -ForegroundColor Green
                                 Write-Host "Reboot once to free what already leaked; after that check: Get-Content `"$TLF_Dir\log.txt`" -Tail 3" }
  else { Write-Host "Installed, but the test run did not set the value: '$last'. Report what it printed." -ForegroundColor Yellow }
}
