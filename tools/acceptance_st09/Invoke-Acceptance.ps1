#Requires -Version 5.1
[CmdletBinding()]
param([Parameter(Mandatory)][string]$RunFolder)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$kit = $PSScriptRoot

function Assert-Offline {
    $links = @([Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object {
        if ($_.OperationalStatus -ne 'Up') { return $false }
        if ($_.NetworkInterfaceType -in 'Loopback','Tunnel') { return $false }
        $props = $_.GetIPProperties()
        $hasGateway = @($props.GatewayAddresses | Where-Object {
            $addr = $_.Address.ToString()
            $addr -and $addr -ne '0.0.0.0' -and $addr -ne '::'
        }).Count -gt 0
        if ($hasGateway) { return $true }
        $label = "$($_.Name) $($_.Description)"
        if ($label -match 'Loopback|vEthernet|Hyper-V|WSL|Bluetooth|VirtualBox|VMware|TAP-|TUN') {
            return $false
        }
        $hasRoutable = @($props.UnicastAddresses | Where-Object {
            $ip = $_.Address
            -not $ip.IsIPv6LinkLocal -and -not [Net.IPAddress]::IsLoopback($ip) -and
                -not $ip.ToString().StartsWith('169.254.')
        }).Count -gt 0
        return $hasRoutable
    })
    if ($links.Count) {
        $summary = ($links | ForEach-Object { "$($_.Name) ($($_.NetworkInterfaceType))" }) -join ', '
        throw "Disconnect external interfaces on the test host: $summary"
    }
}

function Start-Candidate([string]$Exe, [string[]]$Arguments, [string]$Profile, [switch]$Desktop) {
    Assert-Offline
    $null = [IO.Directory]::CreateDirectory($Profile)
    $info = [Diagnostics.ProcessStartInfo]::new($Exe)
    $info.Arguments = ($Arguments | ForEach-Object { '"' + $_ + '"' }) -join ' '
    $info.WorkingDirectory = $run
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardInput = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.StandardOutputEncoding = [Text.Encoding]::UTF8
    $info.StandardErrorEncoding = [Text.Encoding]::UTF8
    $info.EnvironmentVariables.Clear()
    foreach ($key in 'SystemRoot','WINDIR','COMSPEC','NUMBER_OF_PROCESSORS','SystemDrive') {
        $value = [Environment]::GetEnvironmentVariable($key)
        if ($value) { $info.EnvironmentVariables[$key] = $value }
    }
    $info.EnvironmentVariables['PATH'] = Join-Path $env:SystemRoot 'System32'
    foreach ($key in 'TEMP','TMP','TMPDIR','APPDATA','LOCALAPPDATA','USERPROFILE','HOME') {
        $info.EnvironmentVariables[$key] = $Profile
    }
    if ($Desktop) { $info.EnvironmentVariables['QT_QPA_PLATFORM'] = 'offscreen' }
    return [Diagnostics.Process]::Start($info)
}

function Stop-TimedOutCandidate([Diagnostics.Process]$Process) {
    if (-not $Process.HasExited) {
        & (Join-Path $env:SystemRoot 'System32\taskkill.exe') /PID $Process.Id /T /F |
            Out-File -LiteralPath (Join-Path $run 'timeout.log') -Append -Encoding utf8
        $null = $Process.WaitForExit(5000)
    }
}

function Read-ProcessLog([Threading.Tasks.Task[string]]$Reader) {
    if ($Reader.Wait(5000)) { return $Reader.GetAwaiter().GetResult() }
    return '[Stream did not close within five seconds.]'
}

function Invoke-Candidate(
    [string]$Exe, [string[]]$Arguments, [string]$Log, [int]$Expected = 0,
    [int]$Timeout = 30000, [switch]$Secret, [switch]$Desktop
) {
    $profileName = if ($Desktop) { 'desktop' } else { 'server' }
    $process = Start-Candidate $Exe $Arguments (Join-Path $run "profiles\$profileName") -Desktop:$Desktop
    try {
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        $timedOut = -not $process.WaitForExit($Timeout)
        if ($timedOut) { Stop-TimedOutCandidate $process }
        $code = if ($process.HasExited) { $process.ExitCode } else { 'still-running' }
        $outputText = Read-ProcessLog $stdout
        if ($Secret) {
            "exit=$code timeout=$timedOut (credentials omitted)" | Set-Content -LiteralPath $Log -Encoding utf8
        } else {
            "exit=$code timeout=$timedOut", "stdout:", $outputText, "stderr:", (Read-ProcessLog $stderr) |
                Set-Content -LiteralPath $Log -Encoding utf8
        }
        if ($timedOut) { throw "Timed out: $Log" }
        if ($code -ne $Expected) { throw "Expected exit $Expected, got $code. See $Log" }
        return $outputText.Trim()
    } finally { $process.Dispose() }
}

function Get-Digest([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Get-Uploads([IO.FileInfo[]]$Items) {
    foreach ($item in $Items) {
        @{name=$item.Name; data=[Convert]::ToBase64String([IO.File]::ReadAllBytes($item.FullName))}
    }
}

function Invoke-ServerCall([string]$Op, [hashtable]$Fields, [string]$File, [int]$Expected = 200) {
    Assert-Offline
    $endpoint = if ($Fields.ContainsKey('files')) { '/files' } else { '/api' }
    $request = [Net.HttpWebRequest]::Create("$origin$endpoint")
    $request.Method = 'POST'
    $request.Proxy = $null
    $request.AllowAutoRedirect = $false
    $request.Headers['Authorization'] = "Bearer $token"
    $request.Headers['Origin'] = $origin
    $request.Timeout = 20000
    $request.ReadWriteTimeout = 20000
    $request.ContentType = 'application/json'
    $packet = @{op=$Op} + $Fields
    if ($Fields.ContainsKey('files')) {
        # The /files contract transports the upload list as a JSON string.
        $packet.files = ConvertTo-Json -InputObject $Fields['files'] -Depth 4 -Compress
    }
    $bytes = [Text.Encoding]::UTF8.GetBytes(($packet | ConvertTo-Json -Depth 12 -Compress))
    $request.ContentLength = $bytes.Length
    $send = $request.GetRequestStream()
    try { $send.Write($bytes, 0, $bytes.Length) } finally { $send.Dispose() }
    try { $response = $request.GetResponse() }
    catch [Net.WebException] {
        if (-not $_.Exception.Response) { throw }
        $response = $_.Exception.Response
    }
    $target = Join-Path $stageFolder $File
    try {
        $receive = $response.GetResponseStream()
        $save = [IO.File]::Create($target)
        try { $receive.CopyTo($save) } finally { $save.Dispose(); $receive.Dispose() }
        $code = [int]$response.StatusCode
        "$Op HTTP $code $File" | Add-Content -LiteralPath (Join-Path $stageFolder 'http.log')
        if ($code -ne $Expected) { throw "Expected HTTP $Expected, got $code for $Op. See $target" }
        if ($response.ContentType -like 'application/json*') {
            Get-Content -LiteralPath $target -Raw -Encoding utf8 | ConvertFrom-Json
        }
    } finally { $response.Dispose() }
}

function Invoke-ServerStage([string]$Data, [string]$Stage, [scriptblock]$Work) {
    $stageFolder = Join-Path $run $Stage
    $null = [IO.Directory]::CreateDirectory($stageFolder)
    $process = Start-Candidate $server @($Data,'serve','--stdin') (Join-Path $run 'profiles\server')
    $stdout = $null
    $origin = $null
    $primaryFailed = $false
    try {
        $stderr = $process.StandardError.ReadToEndAsync()
        $originLine = $process.StandardOutput.ReadLineAsync()
        if (-not $originLine.Wait(30000)) { throw "Server startup timed out: $Stage" }
        $origin = $originLine.GetAwaiter().GetResult()
        $stdout = $process.StandardOutput.ReadToEndAsync()
        if ($origin -cnotmatch '^http://127\.0\.0\.1:[0-9]{1,5}$') {
            throw "Expected a loopback HTTP origin: $Stage"
        }
        $origin | Set-Content -LiteralPath (Join-Path $stageFolder 'origin.txt') -Encoding ascii
        & $Work
    } catch {
        $primaryFailed = $true
        throw
    } finally {
        try {
            if (-not $process.HasExited) { $process.StandardInput.WriteLine() }
            $timedOut = -not $process.WaitForExit(12000)
            if ($timedOut) { Stop-TimedOutCandidate $process }
            $code = if ($process.HasExited) { $process.ExitCode } else { 'still-running' }
            if ($null -eq $stdout -and $originLine.Wait(5000)) {
                $origin = $originLine.GetAwaiter().GetResult()
                $stdout = $process.StandardOutput.ReadToEndAsync()
            }
            $tail = if ($null -ne $stdout) { Read-ProcessLog $stdout }
            $origin, $tail | Set-Content -LiteralPath (Join-Path $stageFolder 'stdout.log') -Encoding utf8
            Read-ProcessLog $stderr | Set-Content -LiteralPath (Join-Path $stageFolder 'stderr.log') -Encoding utf8
            "exit=$code shutdownTimeout=$timedOut" | Set-Content -LiteralPath (Join-Path $stageFolder 'exit.txt') -Encoding ascii
            if (-not $primaryFailed) {
                if ($timedOut) { throw "Server shutdown timed out: $Stage" }
                if ($code -ne 0) { throw "Server exited with ${code}: $Stage" }
            }
        } finally { $process.Dispose() }
    }
}

function Assert-Library([string]$Kind, [string]$Id) {
    $record = Invoke-ServerCall 'open' @{project=$Id} "$Kind-open.json"
    if ($record.id -cne $Id -or $record.role -cne 'editor') { throw "Unexpected library identity: $Kind" }
    $classes = @{}
    foreach ($row in $record.catalog.classes) { $classes.Add($row.id, "$($row.role)/$($row.code)") }
    $attributes = @{}
    foreach ($row in $record.model.attributes.PSObject.Properties) { $attributes.Add($row.Name, $row.Value.code) }
    $links = @(foreach ($definition in $record.model.definitions.PSObject.Properties.Name) {
        if ($definition -like 'property/*') {
            $parts = $definition.Split('/')
            "$($classes[$parts[1]])/$($attributes[$parts[2]])"
        }
    })
    if ((($classes.Values | Sort-Object) -join ',') -cne 'equipment/008,tag/008,tag/009' -or
        (($attributes.Values | Sort-Object) -join ',') -cne '0007,0008' -or
        (($links | Sort-Object) -join ',') -cne 'tag/008/0007,tag/009/0008') {
        throw "Unexpected synthetic library content: $Kind"
    }
}

function Assert-Projects([int]$Count, [string]$Label) {
    $inventory = Invoke-ServerCall 'list' @{} "projects-$Label.json"
    $station = @($inventory.projects | Where-Object { $_.id -ceq $project -and $_.role -ceq 'reader' })
    if ($null -ne $inventory.reference -or @($inventory.projects).Count -ne $Count -or $station.Count -ne 1) {
        throw 'Unexpected Server inventory or reader grant.'
    }
}

Assert-Offline
if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Run in 64-bit Windows PowerShell on Windows x64.' }
& (Join-Path $kit 'Verify-Kit.ps1') -RunFolder $RunFolder
$run = (Get-Item -LiteralPath $RunFolder).FullName
$seedFiles = @(Get-ChildItem -LiteralPath (Join-Path $kit 'samples\seed') -File)
if ($seedFiles.Count -ne 1) { throw "Expected exactly one seed project file, got $($seedFiles.Count)." }
$seed = $seedFiles[0]
$project = $seed.Name.Split('.')[0]
$revisions = @('R1','R2','R1')
$desktop = Join-Path $run 'Soma\Soma.exe'
$server = Join-Path $run 'SomaServer\SomaServer.exe'
$local = Join-Path $run 'Soma\.local'
$diagnostics = Join-Path $local 'diagnostics'
$null = [IO.Directory]::CreateDirectory((Join-Path $diagnostics 'projects'))
$diagnosticsProject = Join-Path (Join-Path $diagnostics 'projects') $seed.Name
Copy-Item -LiteralPath $seed.FullName -Destination $diagnosticsProject
foreach ($language in 'en','ru') {
    $language | Set-Content -LiteralPath (Join-Path $local 'language.txt') -Encoding ascii -NoNewline
    $desktopLog = Join-Path $run "desktop-$language.log"
    try {
        $null = Invoke-Candidate $desktop @('--diagnostics') $desktopLog -Timeout 180000 -Desktop
    } catch {
        $diagError = Join-Path $local 'tmp\diagnostics-error.txt'
        if (Test-Path -LiteralPath $diagError) {
            Copy-Item -LiteralPath $diagError -Destination (Join-Path $run "desktop-$language-diagnostics-error.txt") -Force
            "`ndiagnostics-error.txt:`n" + (Get-Content -LiteralPath $diagError -Raw -Encoding utf8) |
                Add-Content -LiteralPath $desktopLog -Encoding utf8
        }
        throw
    }
    $metrics = Get-Content -LiteralPath (Join-Path $diagnostics 'metrics.json') -Raw -Encoding utf8 | ConvertFrom-Json
    if (-not (Test-Path -LiteralPath (Join-Path $diagnostics 'ready')) -or
        @($metrics.exports).Count -ne 6 -or (Get-Digest $diagnosticsProject) -cne (Get-Digest $seed.FullName)) {
        throw "Desktop diagnostics failed: $language"
    }
    for ($index = 0; $index -lt 6; $index++) {
        $file = Join-Path (Join-Path $diagnostics 'exports') $metrics.exports[$index]
        & (Join-Path $kit 'Compare-Export.ps1') -Actual $file -Revision $revisions[[Math]::Floor($index / 2)]
    }
    $evidence = [IO.Directory]::CreateDirectory((Join-Path $run "desktop-$language")).FullName
    foreach ($name in 'metrics.json','ready','exports') {
        Move-Item -LiteralPath (Join-Path $diagnostics $name) -Destination $evidence
    }
}

$data = Join-Path $run 'ServerData'
$ids = @{}
$null = Invoke-Candidate $server @($data,'init') (Join-Path $run 'init.log')
$token = Invoke-Candidate $server @($data,'issue','qa09') (Join-Path $run 'issue.log') -Secret
$null = Invoke-Candidate $server @($data,'role','qa09','Creator') (Join-Path $run 'role.log')
$imported = Invoke-Candidate $server @($data,'import',$seed.FullName) (Join-Path $run 'import.log')
if ($imported -cne $project) { throw 'Server imported a different project ID.' }
$null = Invoke-Candidate $server @($data,'grant',$project,'qa09','reader') (Join-Path $run 'grant.log')
$fixtures = @{
    CSV = @(Get-ChildItem -LiteralPath (Join-Path $kit 'samples\lib') -File | Sort-Object Name)
    XLSX = @(Get-Item -LiteralPath (Join-Path $kit 'samples\library.xlsx'))
}
$badHash = '0' * 64
Invoke-ServerStage $data 'first' {
    Assert-Projects 1 'initial'
    $null = Invoke-ServerCall 'library' @{} 'missing-rdl.json' 422
    $rejected = Get-Item -LiteralPath (Join-Path $kit 'samples\reject.xlsx')
    $null = Invoke-ServerCall 'ismPreview' @{files=@(Get-Uploads @($rejected)); mode='new'} 'formula.json' 422
    foreach ($kind in 'CSV','XLSX') {
        $fields = @{files=@(Get-Uploads $fixtures[$kind]); mode='new'}
        $preview = Invoke-ServerCall 'ismPreview' $fields "$kind-preview.json"
        if ($preview.counts.add -ne 7 -or @($preview.errors).Count -or @($preview.warnings).Count) {
            throw "Unexpected library preview: $kind"
        }
        $apply = $fields + @{name="ST09 $kind"; fingerprint=$badHash}
        $null = Invoke-ServerCall 'ismApply' $apply "$kind-stale.json" 409
        if ($kind -ceq 'CSV') {
            $edited = @(Get-Uploads $fixtures[$kind])
            $attributesCsv = $edited | Where-Object { $_.name -ceq 'ISM Attributes.csv' }
            $original = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($attributesCsv.data))
            $changed = $original.Replace('Opening', 'Revised opening')
            if ($changed -ceq $original) { throw 'Could not prepare the changed-input case.' }
            $attributesCsv.data = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($changed))
            $null = Invoke-ServerCall 'ismApply' @{
                files=$edited; mode='new'; name=$apply.name; fingerprint=$preview.fingerprint
            } 'changed-input.json' 409
        }
        Assert-Projects (1 + $ids.Count) "after-rejected-$kind"
        $apply.fingerprint = $preview.fingerprint
        $accepted = Invoke-ServerCall 'ismApply' $apply "$kind-applied.json"
        $ids.Add($kind, $accepted.id)
        Assert-Library $kind $accepted.id
    }
    Assert-Projects 3 'after-imports'
}

$ids | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $run 'library-ids.json') -Encoding utf8
$before = @{}
foreach ($id in @($project) + @($ids.Values)) {
    $before.Add($id, (Get-Digest (Join-Path $data "projects\$id.soma.sqlite")))
}
$archive = Join-Path $run 'backup.zip'
$recovery = Join-Path $run 'Recovery'
foreach ($stage in 'restart','restored') {
    if ($stage -eq 'restored') {
        $hash = Invoke-Candidate $server @($data,'backup',$archive) (Join-Path $run 'backup.log')
        if ((Get-Digest $archive) -cne $hash) { throw 'Backup digest mismatch.' }
        $invalid = Join-Path $run 'InvalidRecovery'
        $null = Invoke-Candidate $server @($invalid,'restore',$archive,$badHash) (Join-Path $run 'invalid-restore.log') -Expected 1
        if (Test-Path -LiteralPath $invalid) { throw 'Invalid restore created a destination.' }
        $null = Invoke-Candidate $server @($recovery,'restore',$archive,$hash) (Join-Path $run 'restore.log')
        $data = $recovery
    }
    $null = Invoke-Candidate $server @($data,'check') (Join-Path $run "$stage-check.log")
    Invoke-ServerStage $data $stage {
        Assert-Projects 3 'after-reopen'
        foreach ($kind in 'CSV','XLSX') { Assert-Library $kind $ids[$kind] }
        for ($index = 0; $index -lt $revisions.Count; $index++) {
            $revision = $revisions[$index]
            foreach ($format in 'CSV','XLSX') {
                $extension = if ($format -ceq 'CSV') { 'zip' } else { 'xlsx' }
                $file = "$index-$revision-direct.$extension"
                $null = Invoke-ServerCall 'export' @{
                    project=$project; destination='Synapse'; format=$format; revision=$revision
                } $file
                & (Join-Path $kit 'Compare-Export.ps1') -Actual (Join-Path $stageFolder $file) -Revision $revision
            }
            if ($stage -ceq 'restored') { continue }
            $reference = Join-Path $kit "expected\$revision"
            foreach ($inputFormat in 'CSV','XLSX') {
                $files = if ($inputFormat -ceq 'CSV') {
                    Get-ChildItem -LiteralPath (Join-Path $reference 'CSV') -File | Sort-Object Name
                } else {
                    Get-Item -LiteralPath (Join-Path $reference 'Workbook.xlsx')
                }
                $prefix = "$index-$revision-$inputFormat"
                if ($index -eq 0 -and $inputFormat -ceq 'CSV') {
                    $incomplete = @($files | Where-Object Name -cne 'Classes.csv')
                    $null = Invoke-ServerCall 'viewFile' @{files=@(Get-Uploads $incomplete)} 'incomplete.json' 422
                }
                $fields = @{files=@(Get-Uploads @($files))}
                $preview = Invoke-ServerCall 'viewFile' $fields "$prefix-preview.json"
                if ($index -eq 0) {
                    $null = Invoke-ServerCall 'convertFile' ($fields + @{fingerprint=$badHash; format=$inputFormat}) "$prefix-stale.json" 409
                }
                foreach ($format in 'CSV','XLSX') {
                    $extension = if ($format -ceq 'CSV') { 'zip' } else { 'xlsx' }
                    $file = "$prefix-to-$format.$extension"
                    $null = Invoke-ServerCall 'convertFile' ($fields + @{fingerprint=$preview.fingerprint; format=$format}) $file
                    & (Join-Path $kit 'Compare-Export.ps1') -Actual (Join-Path $stageFolder $file) -Revision $revision
                }
            }
        }
    }
    foreach ($id in $before.Keys) {
        if ((Get-Digest (Join-Path $data "projects\$id.soma.sqlite")) -cne $before[$id]) {
            throw "Project bytes changed after $stage for $id"
        }
    }
}
Assert-Offline
& (Join-Path $kit 'Verify-Kit.ps1')
'PASS: Desktop EN/RU, 36 exports, four conversions, library import, restart and restore. Visible UI checks are separate.' |
    Tee-Object -FilePath (Join-Path $run 'automatic-result.txt')
