# Run from a prepared local kit on Windows x64. No elevation or developer tools required.
param([switch]$Cold, [switch]$Offline)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = $PSScriptRoot
if (-not $root.StartsWith('D:\Soma\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Use a directory under D:\Soma' }
$spec = Get-Content -LiteralPath "$root\kit.json" -Encoding UTF8 -Raw | ConvertFrom-Json
$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$boot = $os.LastBootUpTime.ToUniversalTime()
$toolsFound = @(Get-Command python.exe,py.exe,cl.exe,git.exe,node.exe,dotnet.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name)
function Get-ActiveInterfaces {
    @([Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object {
        $_.OperationalStatus -eq 'Up' -and $_.NetworkInterfaceType -ne 'Loopback'
    }).Count
}
$links = Get-ActiveInterfaces
if ($Offline -and $links) { throw 'Offline run requires no active non-loopback interfaces' }
if ($Cold -and ($boot -le [DateTimeOffset]::Parse($spec.prepared).UtcDateTime -or (Test-Path "$root\started"))) {
    throw 'Cold run requires an unused kit and a boot after preparation'
}
if (Test-Path "$root\started") { throw 'Use a fresh prepared kit' }
$null = New-Item -ItemType File -Path "$root\started" -ErrorAction Stop
$system = [ordered]@{
    os=$os.Caption; build=$os.BuildNumber; boot=$boot.ToString('o'); cpu=$cpu.Name; cpuLoad=$cpu.LoadPercentage
    freeBytes=([IO.DriveInfo]::new('D:\')).AvailableFreeSpace; ram=$os.TotalVisibleMemorySize * 1024
    toolsOnPath=$toolsFound; linksBefore=$links; requireOffline=[bool]$Offline; coldRequested=[bool]$Cold
    revision=$spec.revision; started=[DateTime]::UtcNow.ToString('o')
}
$system | ConvertTo-Json | Set-Content -LiteralPath "$root\system.json" -Encoding UTF8
$runs = @()
foreach ($label in 'classic','extended') {
    $folder = "$root\$label\Soma"
    $data = "$folder\.local\diagnostics"
    $temp = "$folder\.local\tmp"
    $count = if ($label -eq 'classic') { 5 } else { 1 }
    for ($i=1; $i -le $count; $i++) {
        if ($Offline -and (Get-ActiveInterfaces)) { throw 'Network state changed' }
        $ready = "$data\ready"
        if (Test-Path -LiteralPath $ready) { Remove-Item -LiteralPath $ready }
        $info = [Diagnostics.ProcessStartInfo]::new("$folder\Soma.exe",'--diagnostics')
        $info.WorkingDirectory = $folder
        $info.UseShellExecute = $false
        $info.WindowStyle = 'Hidden'
        $info.EnvironmentVariables.Clear()
        $info.EnvironmentVariables['PATH'] = "$env:SystemRoot\System32"
        $info.EnvironmentVariables['SYSTEMROOT'] = $env:SystemRoot
        $info.EnvironmentVariables['WINDIR'] = $env:SystemRoot
        foreach ($key in 'TEMP','TMP','TMPDIR','APPDATA','LOCALAPPDATA','USERPROFILE','HOME') {
            $info.EnvironmentVariables[$key] = $temp
        }
        $opened = $peak = $samples = 0
        $clock = [Diagnostics.Stopwatch]::StartNew()
        $p = [Diagnostics.Process]::Start($info)
        try {
            while (!$p.HasExited) {
                $p.Refresh()
                $peak = [Math]::Max([long]$peak,$p.PrivateMemorySize64)
                $samples++
                if (!$opened -and [IO.File]::Exists($ready)) { $opened = $clock.Elapsed.TotalMilliseconds }
                if ($clock.Elapsed.TotalSeconds -gt 180) { $p.Kill(); throw 'Desktop timed out' }
                $null = $p.WaitForExit(100)
            }
            if ($p.ExitCode -or !$opened -or !$peak) { throw "Failed $label trial $i. Inspect $temp" }
        } finally { $p.Dispose() }
        $record = Get-Content -LiteralPath "$data\metrics.json" -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($record.metrics.processes -ne 1) { throw 'Unexpected child process. Review the group memory trace.' }
        if ($record.exports.Count -ne 6) { throw 'Missing export' }
        foreach ($name in $record.exports) {
            $path = Join-Path "$data\exports" $name
            if (!(Test-Path -LiteralPath $path)) { throw "Missing $name" }
            if ([IO.Path]::GetExtension($name) -eq '.xlsx') {
                if ((Get-Item -LiteralPath $path).Length -lt 1) { throw 'Empty workbook' }
            } else {
                $expected = if ($label -eq 'classic') { 22 } else { 27 }
                if (@(Get-ChildItem -LiteralPath $path -Filter '*.csv').Count -ne $expected) { throw 'Incomplete CSV set' }
            }
        }
        $runs += [ordered]@{schema=$label; run=$i; open=$opened; peakMiB=$peak/1MB; samples=$samples; data=$record}
        ConvertTo-Json -InputObject $runs -Depth 6 | Set-Content -LiteralPath "$root\runs.json" -Encoding UTF8
        Write-Output "$label $i OK"
    }
}
$system['linksAfter'] = Get-ActiveInterfaces
if ($Offline -and $system.linksAfter) { throw 'Network enabled during trial' }
foreach ($file in $spec.files) {
    $stream = [IO.File]::OpenRead((Join-Path $root $file.path))
    $hash = [Security.Cryptography.SHA256]::Create()
    try {
        $actual = [BitConverter]::ToString($hash.ComputeHash($stream)).Replace('-','')
        if ($actual -ne $file.sha256) { throw "Unexpected content in $($file.path)" }
    } finally { $hash.Dispose(); $stream.Dispose() }
}
$system['completed'] = [DateTime]::UtcNow.ToString('o')
$system | ConvertTo-Json | Set-Content -LiteralPath "$root\system.json" -Encoding UTF8
Write-Output "Desktop measurements complete. Keep $root for independent content checks."
