#Requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Actual,
    [Parameter(Mandatory)][ValidateSet('R1','R2')][string]$Revision
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Get-ArchiveMembers([string]$Path, [switch]$Workbook) {
    $members = [Collections.Generic.Dictionary[string,string]]::new([StringComparer]::Ordinal)
    $archive = [IO.Compression.ZipFile]::OpenRead($Path)
    $algorithm = [Security.Cryptography.SHA256]::Create()
    try {
        foreach ($entry in $archive.Entries) {
            # The export timestamp lives in OOXML core metadata.
            if ($Workbook -and $entry.FullName -ceq 'docProps/core.xml') { continue }
            $stream = $entry.Open()
            try {
                $digest = [BitConverter]::ToString($algorithm.ComputeHash($stream)).Replace('-', '')
                $members.Add($entry.FullName, $digest)
            } finally { $stream.Dispose() }
        }
        return $members
    } finally {
        $algorithm.Dispose()
        $archive.Dispose()
    }
}

function Get-CsvMembers([string]$Path) {
    $members = [Collections.Generic.Dictionary[string,string]]::new([StringComparer]::Ordinal)
    foreach ($entry in Get-ChildItem -LiteralPath $Path -Force) {
        if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Unexpected CSV directory entry: $($entry.Name)"
        }
        $members.Add($entry.Name, (Get-FileHash -LiteralPath $entry.FullName -Algorithm SHA256).Hash)
    }
    return $members
}

$item = Get-Item -LiteralPath $Actual
$baseline = Join-Path $PSScriptRoot "expected\$Revision"
if ($item.PSIsContainer) {
    $observed = Get-CsvMembers $item.FullName
    $expected = Get-CsvMembers (Join-Path $baseline 'CSV')
} elseif ($item.Extension -eq '.zip') {
    $observed = Get-ArchiveMembers $item.FullName
    $expected = Get-CsvMembers (Join-Path $baseline 'CSV')
} elseif ($item.Extension -eq '.xlsx') {
    $observed = Get-ArchiveMembers $item.FullName -Workbook
    $expected = Get-ArchiveMembers (Join-Path $baseline 'Workbook.xlsx') -Workbook
} else {
    throw "Expected a CSV directory, CSV ZIP, or XLSX workbook: $Actual"
}

foreach ($name in $expected.Keys | Sort-Object) {
    if (-not $observed.ContainsKey($name)) { throw "Missing member: $name" }
    if ($observed[$name] -cne $expected[$name]) { throw "Changed member: $name" }
}
foreach ($name in $observed.Keys | Sort-Object) {
    if (-not $expected.ContainsKey($name)) { throw "Unexpected member: $name" }
}
Write-Output "PASS $Revision $($item.FullName) ($($expected.Count) members)"
