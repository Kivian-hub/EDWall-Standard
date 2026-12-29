# Windows x64 offline acceptance for Tectum Standard 1.3.0-rc.1

Run on a separate, agreed Windows x64 test machine or VM with Windows PowerShell 5.1 and a local Edge or Chrome installation. Keep its external network disconnected for the entire run. The automatic replay checks that only loopback interfaces are active. Record the Windows build, test machine or guest, isolation method, browser version and whether developer tools are present in the run record. The kit uses the Windows shell and .NET. Python, Excel and Git are optional for the test host.

Check the outer kit SHA-256 against the kit receipt before extraction. Extract into a new folder. Run commands in 64-bit Windows PowerShell from that folder. Use short local paths and fresh run folders. The steps below use C:\StandardCheck as an example.

## Verify and run

    .\Verify-Kit.ps1
    .\Invoke-Acceptance.ps1 -RunFolder C:\StandardCheck\auto

Keep the PowerShell output and the whole run directory. The runner verifies the kit, extracts the exact archives, and uses loopback and isolated profiles. It records subprocess results, HTTP responses, both Desktop diagnostic runs, synthetic imports, Server projects and grants, all four conversion routes, restart and restore. It checks 36 exports against the reference exports, including R1 → R2 → R1. A rejected formula, incomplete CSV, stale fingerprint, missing library and bad restore hash have explicit expected outcomes. Only the disposable authentication key stays out of the CLI logs. A timeout or failed assertion ends the run. Start a new run folder for a retry.

The CSV comparison checks the uncompressed bytes and names of all 22 tables. The XLSX comparison checks all uncompressed members except docProps/core.xml, which contains the document timestamp. The pinned workbooks were independently checked for cell values and types when the reference data was prepared. A differing member is reported by name. If a workbook has a benign serialization difference, preserve it and compare values and cell types independently before deciding its status.

## Visible Desktop and rollback

    .\Verify-Kit.ps1 -RunFolder C:\StandardCheck\visible
    & 'C:\StandardCheck\visible\Soma\Soma.exe'

1. Open the seeded station in the Workspace and open the full editor. Record that the editor loads in the local browser and the English UI is usable. Change the UI to Russian using Settings, reopen the application and verify that the language persists and the project identifier is unchanged.
2. In the project standard export, choose **Basic format** (1.0.0) and export R1, R2 and R1 again as CSV and XLSX. Save each in its own destination. Compare each actual result with the corresponding revision using the command below. Inspect the two revisions of the tag mask and retain the observed identifiers, versions and screenshots.
3. Close both the application and its editor. Record the project SHA-256. Copy the closed Soma application directory, including .local, to a new directory inside the stand. Open the copy, confirm the same published revisions and repeat one R1 export. Compare the copied project hash before reopening and after export. This checks recovery of a closed copy of the same build.

    .\Compare-Export.ps1 -Actual 'C:\StandardCheck\exports\R1.xlsx' -Revision R1

## Visible Server and recovery

With the visible Desktop closed, prepare a separate Server data directory in the same visible stand. Run the Server commands from the kit folder, check each exit code, and collect the outputs except for the temporary key. Complete the browser steps before stopping the foreground Server with Ctrl+C.

    $s = 'C:\StandardCheck\visible\SomaServer\SomaServer.exe'
    $data = 'C:\StandardCheck\visible\ServerData'
    $id = '28b7605291864184a7ad111f73ed198c'
    & $s $data init
    $key = & $s $data issue qa09-visible
    & $s $data role qa09-visible Creator
    & $s $data import (Join-Path $PWD "samples\seed\$id.soma.sqlite")
    & $s $data grant $id qa09-visible reader
    Write-Host $key  # Display privately before starting Server.
    & $s $data serve

1. In a second console in the isolated guest, start a new browser profile with the printed 127.0.0.1 URL. Set $browser to the full path of the local Edge or Chrome executable and $origin to the printed URL. Sign in with the temporary key displayed in the first console. Keep it out of screenshots and logs.

       & $browser '--user-data-dir=C:\StandardCheck\visible\server-browser' '--no-first-run' '--no-proxy-server' $origin

2. Sign in and confirm the seed station is readable and its edit actions are absent for this user. Switch EN/RU and verify the current project remains selected. Download both revisions in both formats. Use Compare-Export.ps1 to verify each result.
3. Use Open file → Queue for samples\library.xlsx, then Validate queue → Apply entire queue. Repeat with the four files in samples\lib in a new project. Each preview gives seven additions and no warnings. Inspect three class definitions, two attributes and the two functional class links 008 → 0007 and 009 → 0008. The equipment role of 008 has its own identifier. Check that samples\reject.xlsx reports a formula error and creates no project.
4. Stop Server and save a backup. Use the deliberate wrong hash first, then the returned digest to restore to a new directory. The wrong digest must exit 1 and leave no destination. Run check, restart from Recovery, sign in and verify the original projects, roles, links and a repeated R1 export.

       $archive = 'C:\StandardCheck\visible\backup.zip'
       $sum = & $s $data backup $archive
       Get-FileHash -LiteralPath $archive -Algorithm SHA256
       & $s 'C:\StandardCheck\visible\BadRecovery' restore $archive ('0' * 64)
       & $s 'C:\StandardCheck\visible\Recovery' restore $archive $sum
       & $s 'C:\StandardCheck\visible\Recovery' check
       & $s 'C:\StandardCheck\visible\Recovery' serve

## Run record

Record expected behavior, actual result, PASS/FAIL/PENDING, and evidence for each row. Keep the full shell commands and return codes, browser version, screenshots, export checks and the evidence hashes.

| Scenario | Expected |
|---|---|
| Kit and unpacking | Entire inventory and candidate archive digests match. |
| Desktop diagnostics | EN and RU run to completion, 12 exports match, source seed stays unchanged. |
| Server automation | 24 exports match, including all four conversions. Expected rejections and grants hold after restart and recovery. |
| Visible Desktop | Workspace and full editor render, locale persists, six exports and the restored copy reproduce. |
| Visible Server | Loopback sign-in, reader scope, four downloads, both allowed library imports, formula rejection and restored R1 reproduce. |
| Stand and isolation | Separate Windows x64 without developer tools, local browser and external networking disconnected for the whole run. |

The sample project and libraries are synthetic. Each reference revision has 22 tables and 253 data rows in version 1.0.0 of the basic format. The samples exercise local library import on the no-RDL candidates. They do not exercise a proprietary library, a migration from a previous installed build, or the distinct Standard → 3D exchange fixture. The files in provenance preserve the original test commit and receipt.
