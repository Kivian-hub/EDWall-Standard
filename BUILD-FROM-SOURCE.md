# Build EDWall Standard

For a ready-to-use HTML file, [download Portable](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip). These steps are for contributors who want to build from the application source.

Use a clean checkout of [the release tag](https://github.com/Kivian-hub/EDWall-Standard/tree/v2026.12.29) for the published application or `main` for development. Run the commands below in PowerShell from its root with 64-bit Python 3.14. VERSION.txt records the application version and release tag. The [CFIHOS mapping profile and keys](schemas/README.md) are present in the source. The proprietary Extended database is excluded.

## Portable HTML

### Collect the inputs

1. Download the upstream [Pyodide core 314.0.7 archive](https://github.com/pyodide/pyodide/releases/download/314.0.7/pyodide-core-314.0.7.tar.bz2) and the [LICENSE at the same tag](https://raw.githubusercontent.com/pyodide/pyodide/314.0.7/LICENSE). Save them in a new `.local/inputs` folder as `pyodide-core-314.0.7.tar.bz2` and `LICENSE`. Preserve the raw license bytes.
2. Copy `THIRD-PARTY-NOTICES-Portable.txt` from the [Portable ZIP](https://github.com/Kivian-hub/EDWall-Standard/releases/latest/download/EDWall-Standard-Portable.zip) into that folder. The [third-party sources](https://github.com/Kivian-hub/EDWall-Standard/releases/latest) provide corresponding source code. They are not required as runtime input.
3. On a connected build machine, download the three pinned pure-Python wheels. To build offline, transfer the inputs and wheels together.

```powershell
python -m pip download --only-binary=:all: --no-deps --dest .local/inputs/wheels -c requirements.txt openpyxl XlsxWriter et_xmlfile
```

### Build offline

Start with fresh `.local/runtime` and `.local/packages` paths. The archive provides the five runtime files. The separate LICENSE is the sixth file in [the pinned SHA-256 list](src/portable/pyodide.sha256).

```powershell
$archive = '.local/inputs/pyodide-core-314.0.7.tar.bz2'
$expected = '2abdcc2e35208af406e07724cffa85bc582ced97e9028383ecf5462541393f95'
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $expected) { throw 'Unexpected Pyodide archive' }
New-Item -ItemType Directory -Path .local/runtime -ErrorAction Stop
python -m tarfile -e $archive .local/runtime
if ($LASTEXITCODE) { throw 'Extraction failed' }
Copy-Item -LiteralPath .local/inputs/LICENSE -Destination .local/runtime/pyodide/LICENSE
python -m pip install --no-index --find-links .local/inputs/wheels --no-deps --target .local/packages -c requirements.txt openpyxl XlsxWriter et_xmlfile
if ($LASTEXITCODE) { throw 'Check your wheel directory' }
python -B tools/build_portable.py --pyodide .local/runtime/pyodide --packages .local/packages --third-party-notices .local/inputs/THIRD-PARTY-NOTICES-Portable.txt --output ".local/EDWall-Standard Portable.html"
```

The builder checks all six input hashes and the package versions. It creates a separate standard library archive for the HTML, leaving the local runtime unchanged. The copy excludes two maintenance scripts, two type-checker settings files and a directory guide. The complete macholib notice moves into the embedded licenses. All Python modules retain their original contents. Use the pinned list to verify the inputs before packaging.

Open the resulting HTML directly from disk in Edge or Chrome. Choose **Try a sample without a folder** and [check the pump tag](README.md#quickstart). Compare the [expected results](README.md#sample-results) with the R2 export.

## Server for Windows x64

The same source snapshot builds both editions. Use a clean Git checkout of the release tag for a release build. The Server build reads tracked files with `git archive` and stamps the checkout commit into VERSION.txt. If you start from the source ZIP, initialize a local repository and commit the extracted tree first. The resulting version file will record your local commit.

The verified build uses 64-bit Python 3.14.7, PyInstaller 6.22.3, pyinstaller-hooks-contrib 2026.11, the pinned packages from requirements.txt and the Microsoft Visual C++ Redistributable v14 for x64. Create a clean environment as described in [Contributing](CONTRIBUTING.md#local-setup). Install the dependencies and run the build from the checkout root.

```powershell
python -m pip install -r requirements.txt PyInstaller==6.22.3 pyinstaller-hooks-contrib==2026.11
python -B tools/server_candidate.py
```

The ZIP containing the unsigned executable is written to `artifacts/server/<revision>/no-rdl`. This build includes the editor, Server notices, license and instructions. It omits CFIHOS Extended reference data. See [Server instructions](docs/STANDARD.md) for startup, backup and recovery.
