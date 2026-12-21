#Requires -Version 5.1
[CmdletBinding()]
param([string]$RunFolder)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$kit = Get-Item -LiteralPath $PSScriptRoot
$inventoryName = 'SHA256SUMS.txt'
$entries = @(Get-ChildItem -LiteralPath $kit.FullName -Recurse -Force)
foreach ($entry in @($kit) + $entries) {
    if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "Reparse point in kit: $($entry.FullName)"
    }
}

$expected = @{}
foreach ($line in Get-Content -LiteralPath (Join-Path $kit.FullName $inventoryName) -Encoding UTF8) {
    if ($line -cnotmatch '^([0-9a-f]{64})  ((?:[A-Za-z0-9_ .-]+/)*[A-Za-z0-9_ .-]+)$') {
        throw "Invalid inventory line: $line"
    }
    $path = $Matches[2]
    if ($path -eq $inventoryName -or $path.Split('/') -contains '.' -or
        $path.Split('/') -contains '..' -or $expected.ContainsKey($path)) {
        throw "Invalid or repeated inventory path: $path"
    }
    $expected.Add($path, $Matches[1])
}

$count = 0
foreach ($file in $entries | Where-Object { -not $_.PSIsContainer }) {
    $path = $file.FullName.Substring($kit.FullName.Length + 1).Replace('\', '/')
    if ($path -ceq $inventoryName) { continue }
    if (-not $expected.ContainsKey($path)) { throw "Unlisted kit file: $path" }
    $digest = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($digest -cne $expected[$path]) { throw "SHA-256 mismatch: $path" }
    $count++
}
if ($count -eq 0 -or $count -ne $expected.Count) { throw 'Inventory file set is incomplete.' }

$archives = @{
    'input/Soma-1.3.0-rc.1-win64-no-rdl.zip' = 'd0fae98a960fc61e71ed39ee02f9a9d2f4b6e0ce04bd2847ce2330413bfbc78f'
    'input/SomaServer-1.3.0-rc.1-win64-no-rdl.zip' = 'dbf1b72bc0952b298335ea6feb0502c5f0cb437ccddbd3be4f964caf79d8d7b7'
}
foreach ($path in $archives.Keys) {
    if ($expected[$path] -cne $archives[$path]) { throw "Unexpected candidate archive: $path" }
}
Write-Host "Verified $count kit files and both ST-07 archives."

if ($RunFolder) {
    $target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($RunFolder)
    if ($target.StartsWith('\\') -or $target.StartsWith($kit.FullName + '\', 'OrdinalIgnoreCase') -or
        (Test-Path -LiteralPath $target)) {
        throw 'Choose a new local run folder outside the kit.'
    }
    # The target has not been created yet. Check its nearest existing parent and ancestors.
    $parent = [IO.DirectoryInfo]::new($target).Parent
    while ($null -ne $parent) {
        if ($parent.Exists -and ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Reparse point in run folder path: $($parent.FullName)"
        }
        $parent = $parent.Parent
    }
    if ([IO.DriveInfo]::new([IO.Path]::GetPathRoot($target)).DriveType -ne 'Fixed') {
        throw 'Choose a local fixed drive for the run folder.'
    }
    $null = [IO.Directory]::CreateDirectory($target)
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    foreach ($path in $archives.Keys) {
        [IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $kit.FullName $path), $target)
    }
    $projectFolder = Join-Path $target 'Soma\.local\projects'
    $null = [IO.Directory]::CreateDirectory($projectFolder)
    $seedFiles = @(Get-ChildItem -LiteralPath (Join-Path $kit.FullName 'samples\seed') -File)
    if ($seedFiles.Count -ne 1) { throw "Expected exactly one seed project file, got $($seedFiles.Count)." }
    Copy-Item -LiteralPath $seedFiles[0].FullName -Destination $projectFolder
    $stamp = [ordered]@{
        os = [Environment]::OSVersion.VersionString
        os64Bit = [Environment]::Is64BitOperatingSystem
        processor = $env:PROCESSOR_ARCHITECTURE
        shell = $PSVersionTable.PSVersion.ToString()
        utc = [DateTime]::UtcNow.ToString('o')
        inventorySHA256 = (Get-FileHash -LiteralPath (Join-Path $kit.FullName $inventoryName)).Hash.ToLowerInvariant()
    }
    $stamp | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $target 'environment.json') -Encoding UTF8
    Write-Host "Prepared $target. Follow the runbook for isolated product execution."
}
