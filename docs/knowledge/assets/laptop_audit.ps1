<#
laptop_audit.ps1 - what is in this Windows laptop and what fills its disk. Read-only: it changes, deletes and writes nothing.

  powershell -NoProfile -File laptop_audit.ps1                    all sections as text (one to a few minutes)
  powershell -NoProfile -File laptop_audit.ps1 -NoProfileSizes    skip the folder sizes (seconds)
  ... -CodeRoot C:\src     also list rebuildable folders (node_modules, .venv, target ...) in your projects
  ... -Deep                also size Program Files, ProgramData and the other folders of the system drive
  ... -Json                one JSON object instead of text

No administrator rights needed; a value that needs them says so. Works in Windows PowerShell 5.1 and in constrained language mode.
Prints no serial number, computer name or address. Folder names can still be private: read the output before you share it.
Method and the known wrong answers of Windows: laptop-audit.md beside the assets folder.
#>
param([switch]$Json, [switch]$NoProfileSizes, [switch]$Deep, [string]$CodeRoot)
$ErrorActionPreference = 'SilentlyContinue'
$notes = @()

function Row($h) { New-Object psobject -Property $h }
function GB($b) { [double]('{0:F1}' -f ($b / 1GB)).Replace(',', '.') }
function CimDate($d) { if ($d) { '{0:yyyy-MM-dd}' -f $d } }

# Bytes under a folder. robocopy /L only lists; /XJ does not follow junctions; the third row of its summary is bytes in every language.
function Get-TreeBytes([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) { return 0 }
    $rows = @(robocopy $path "$env:TEMP\laptop-audit-never-created" /L /E /XJ /BYTES /NFL /NDL /NJH /NC /NS /R:0 /W:0 /MT:16 |
        Where-Object { $_ -match ':\s+(\d+)\s+\d+\s+\d+\s+\d+\s+\d+\s+\d+\s*$' } | ForEach-Object { [int64]$Matches[1] })
    if ($rows.Count -ge 3) { $rows[2] } else { 0 }
}

# ---- machine and memory
$cs = Get-CimInstance Win32_ComputerSystem; $os = Get-CimInstance Win32_OperatingSystem; $bios = Get-CimInstance Win32_BIOS
$machine = Row @{ maker = $cs.Manufacturer; model = $cs.Model; cpu = @(Get-CimInstance Win32_Processor)[0].Name
    windows = "$($os.Caption) $($os.BuildNumber)"; bios = $bios.SMBIOSBIOSVersion; biosDate = CimDate $bios.ReleaseDate }

$ramType = @{ 24 = 'DDR3'; 26 = 'DDR4'; 27 = 'LPDDR'; 28 = 'LPDDR2'; 29 = 'LPDDR3'; 30 = 'LPDDR4'; 34 = 'DDR5'; 35 = 'LPDDR5' }
$sticks = @(Get-CimInstance Win32_PhysicalMemory | ForEach-Object {
        $t = $ramType[[int]$_.SMBIOSMemoryType]
        Row @{ slot = $_.DeviceLocator; bank = $_.BankLabel; GB = GB $_.Capacity; type = $(if ($t) { $t } else { "code $($_.SMBIOSMemoryType)" })
            socketed = ($_.FormFactor -eq 12 -or $_.FormFactor -eq 8); ratedMTs = $_.Speed; runningMTs = $_.ConfiguredClockSpeed
            maker = "$($_.Manufacturer)".Trim(); part = "$($_.PartNumber)".Trim() } })
$arrays = @(Get-CimInstance Win32_PhysicalMemoryArray)
$channels = @($sticks | ForEach-Object { if ("$($_.slot) $($_.bank)" -match '(?i)(controller\s?\d+)?\W*channel\s?([A-H0-9])') { "$($Matches[1])$($Matches[2])" } } | Sort-Object -Unique)
$sum = 0; $sticks | ForEach-Object { $sum += $_.GB }
$slotCount = 0; $arrays | ForEach-Object { $slotCount += $_.MemoryDevices }
$maxKB = 0; $arrays | ForEach-Object { $maxKB += $(if ($_.MaxCapacityEx) { $_.MaxCapacityEx } else { $_.MaxCapacity }) }
$memory = Row @{ installedGB = $sum; sticks = $sticks.Count; slots = $slotCount; channelsInUse = $channels.Count; firmwareMaxGB = GB ($maxKB * 1KB)
    commitUsedGB = GB (($os.TotalVirtualMemorySize - $os.FreeVirtualMemory) * 1KB); commitLimitGB = GB ($os.TotalVirtualMemorySize * 1KB) }
$notes += 'memory: firmwareMaxGB is what the firmware table says and is often too low. Take the maximum from the maker''s specification.'
if (-not $channels.Count) { $notes += 'memory: this firmware does not name channels. Two equal sticks in two slots normally run dual channel.' }
if (@($sticks | Where-Object { $_.type -like 'LPDDR*' }).Count) { $notes += 'memory: LPDDR is soldered, so it cannot be upgraded.' }

# ---- storage
$disks = @(Get-PhysicalDisk | ForEach-Object {
        $c = $_ | Get-StorageReliabilityCounter
        Row @{ model = $_.FriendlyName; media = "$($_.MediaType)"; bus = "$($_.BusType)"; GB = GB $_.Size; health = "$($_.HealthStatus)"; firmware = $_.FirmwareVersion
            wearPercent = $(if ($c) { $c.Wear } else { 'needs administrator' }); hours = $(if ($c) { $c.PowerOnHours } else { 'needs administrator' }) } })
$volumes = @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | ForEach-Object {
        Row @{ drive = $_.DeviceID; GB = GB $_.Size; freeGB = GB $_.FreeSpace; freePercent = [int]('{0:F0}' -f (100 * $_.FreeSpace / $_.Size)) } })
$usage = @{ 3 = 'available'; 4 = 'in use' }
$slots = @(Get-CimInstance Win32_SystemSlot | ForEach-Object { $u = $usage[[int]$_.CurrentUsage]; Row @{ name = $_.SlotDesignation; firmwareSays = $(if ($u) { $u } else { 'unknown' }) } })
$notes += 'slots: many laptops report wrong or invented slots here. Confirm a free M.2 slot in the service manual or a teardown of the exact model.'

# ---- battery
$full = @(Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity)[0].FullChargedCapacity
$design = @(Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData)[0].DesignedCapacity
$battery = Row @{ fullWh = $(if ($full) { [double]('{0:F1}' -f ($full / 1000)).Replace(',', '.') }); designWh = $(if ($design) { [double]('{0:F1}' -f ($design / 1000)).Replace(',', '.') })
    healthPercent = $(if ($full -and $design) { [int]('{0:F0}' -f (100 * $full / $design)) }); cycles = @(Get-CimInstance -Namespace root/wmi -ClassName BatteryCycleCount)[0].CycleCount }
if ($full -and -not $design) { $notes += 'battery: Windows gave no design capacity here. "powercfg /batteryreport" writes a page that has it.' }

# ---- what fills the disk
$sys = $env:SystemDrive
$bigFiles = @(Get-ChildItem -LiteralPath "$sys\" -File -Force | Where-Object { $_.Length -gt 1GB }) +
    @(Get-ChildItem -Path "$env:LOCALAPPDATA\Packages\*\LocalState\*.vhdx", "$env:LOCALAPPDATA\Docker\wsl\*\*.vhdx", "$env:LOCALAPPDATA\wsl\*\*.vhdx" -File -Force)
$bigFiles = @($bigFiles | Sort-Object Length -Descending | ForEach-Object { Row @{ path = $_.FullName; GB = GB $_.Length } })

$cacheList = @(
    @('npm', "$env:LOCALAPPDATA\npm-cache", 'npm cache clean --force'),
    @('pnpm store', "$env:LOCALAPPDATA\pnpm\store", 'pnpm store prune'),
    @('Yarn', "$env:LOCALAPPDATA\Yarn\Cache", 'yarn cache clean'),
    @('pip', "$env:LOCALAPPDATA\pip\cache", 'pip cache purge'),
    @('uv', "$env:LOCALAPPDATA\uv\cache", 'uv cache prune (unused only) or uv cache clean (all)'),
    @('NuGet', "$env:USERPROFILE\.nuget\packages", 'dotnet nuget locals all --clear'),
    @('Gradle', "$env:USERPROFILE\.gradle\caches", 'stop Gradle, then delete the folder'),
    @('Maven', "$env:USERPROFILE\.m2\repository", 'delete the folder; keep settings.xml beside it'),
    @('Cargo registry', "$env:USERPROFILE\.cargo\registry", 'delete the folder; the next build downloads again'),
    @('Playwright browsers', "$env:LOCALAPPDATA\ms-playwright", 'npx playwright uninstall --all'),
    @('Hugging Face', "$env:USERPROFILE\.cache\huggingface", 'delete model by model; check that each can be downloaded again'),
    @('Crash dumps', "$env:LOCALAPPDATA\CrashDumps", 'delete, unless a crash is being investigated'),
    @('Temp', "$env:TEMP", 'Settings, System, Storage, Temporary files'))
$caches = @($cacheList | ForEach-Object { $b = Get-TreeBytes $_[1]; if ($b -gt 50MB) { Row @{ name = $_[0]; GB = GB $b; path = $_[1]; clearWith = $_[2] } } } | Sort-Object GB -Descending)

$rebuildable = @()
if ($CodeRoot) {
    $names = 'node_modules', '.venv', 'venv', 'target', '.next', '.gradle', '.tox'
    $found = @()
    foreach ($d in (Get-ChildItem -LiteralPath $CodeRoot -Recurse -Depth 4 -Directory -Force | Where-Object { $names -contains $_.Name } | Sort-Object { $_.FullName.Length })) {
        if (-not @($found | Where-Object { $d.FullName.StartsWith("$_\") }).Count) { $found += $d.FullName }
    }
    $rebuildable = @($found | ForEach-Object { Row @{ path = $_; MB = [int]('{0:F0}' -f ((Get-TreeBytes $_) / 1e6)) } } | Sort-Object MB -Descending)
    $notes += 'rebuildable: delete one only when its lock file is committed and the project builds from a fresh clone.'
}

$folders = @()
if (-not $NoProfileSizes) {
    $roots = @($env:USERPROFILE, $env:LOCALAPPDATA, $env:APPDATA)
    if ($Deep) { $roots += "$sys\" }
    foreach ($r in $roots) {
        $folders += @(Get-ChildItem -LiteralPath $r -Directory -Force | Where-Object { -not $_.LinkType -and $_.Name -notin 'Windows', 'Users', 'System Volume Information' } |
            ForEach-Object { $b = Get-TreeBytes $_.FullName; if ($b -gt 500MB) { Row @{ path = $_.FullName; GB = GB $b } } } | Sort-Object GB -Descending | Select-Object -First 15)
    }
    $notes += 'folders: AppData is listed as a whole and again by its parts. Files that exist only in OneDrive count with their full size although they take no space.'
}

$processes = @(Get-Process | Group-Object ProcessName | ForEach-Object { $w = 0; $_.Group | ForEach-Object { $w += $_.PrivateMemorySize64 }; Row @{ name = $_.Name; count = $_.Count; privateGB = GB $w } } |
    Sort-Object privateGB -Descending | Select-Object -First 10)

$out = New-Object psobject -Property @{ machine = $machine; memory = $memory; sticks = $sticks; disks = $disks; volumes = $volumes; slots = $slots; battery = $battery
    bigFiles = $bigFiles; caches = $caches; rebuildable = $rebuildable; folders = $folders; processes = $processes; notes = $notes }
if ($Json) { $out | ConvertTo-Json -Depth 5; return }

function Show($title, $rows, $cols) { "== $title"; if (@($rows).Count) { ($rows | Format-Table $cols -AutoSize -Wrap | Out-String -Width 170).Trim() } else { 'none found' }; '' }
Show 'Machine' $machine ('maker', 'model', 'cpu', 'windows', 'bios', 'biosDate')
Show 'Memory' $memory ('installedGB', 'sticks', 'slots', 'channelsInUse', 'firmwareMaxGB', 'commitUsedGB', 'commitLimitGB')
Show 'Memory sticks' $sticks ('slot', 'GB', 'type', 'socketed', 'ratedMTs', 'runningMTs', 'maker', 'part')
Show 'Disks' $disks ('model', 'media', 'bus', 'GB', 'health', 'firmware', 'wearPercent', 'hours')
Show 'Volumes' $volumes ('drive', 'GB', 'freeGB', 'freePercent')
Show 'Expansion slots as the firmware names them' $slots ('name', 'firmwareSays')
Show 'Battery' $battery ('fullWh', 'designWh', 'healthPercent', 'cycles')
Show 'Single big files' $bigFiles ('GB', 'path')
Show 'Caches that rebuild themselves' $caches ('name', 'GB', 'clearWith')
if ($CodeRoot) { Show 'Rebuildable project folders' $rebuildable ('MB', 'path') }
if (-not $NoProfileSizes) { Show 'Biggest folders' $folders ('GB', 'path') }
Show 'Memory by program' $processes ('name', 'count', 'privateGB')
'== Notes'; $notes | ForEach-Object { "- $_" }
