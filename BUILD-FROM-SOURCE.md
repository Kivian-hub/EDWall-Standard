# Build Tectum Standard 1.3.0-rc.6

**VERSION.txt** records the development revision used for this snapshot. The archive contains the original application code and public build scripts. The pinned upstream runtime is described in **docs/PORTABLE.md** and **src/portable/pyodide.sha256**. Original CFIHOS Extended data and import profiles are supplied separately on their applicable terms.

The verification used Python 3.14.7 x64, Pyodide 314.0.7 and the pinned pure-Python packages listed in **requirements.txt**. Prepare the six Pyodide runtime files listed in **src/portable/pyodide.sha256**, and locally install openpyxl, XlsxWriter and et_xmlfile from the pinned wheels into a directory named PACKAGES. Take **THIRD-PARTY-NOTICES-Portable.txt** from the main release archive.

```powershell
python -B tools/build_portable.py --pyodide RUNTIME --packages PACKAGES --third-party-notices THIRD-PARTY-NOTICES-Portable.txt --output "Tectum Standard Portable.html"
```

Replace RUNTIME and PACKAGES with the corresponding local directory paths. Open the resulting HTML directly from disk. The browser runtime's corresponding upstream source is distributed separately in **Portable-third-party-sources.zip**.

## Server for Windows x64

The same source snapshot builds both editions. Use a clean Git checkout of the release tag. The Server build reads tracked files with `git archive` and stamps the checkout commit into VERSION.txt. If you start from the source ZIP, initialize a local repository and commit the extracted tree first. The resulting version file will record your local commit.

The verified build uses 64-bit Python 3.14.7, PyInstaller 6.22.3, pyinstaller-hooks-contrib 2026.11, the pinned packages from requirements.txt and the Microsoft Visual C++ Redistributable v14 for x64. Install these dependencies in your build environment, then run the following in PowerShell from the checkout root.

```powershell
python -B tools/server_candidate.py
```

The unsigned ZIP is written to `artifacts/server/<revision>/no-rdl`. This build includes the editor, Server notices, license and instructions. It omits CFIHOS Extended reference data. See [Server instructions](docs/STANDARD.md) for startup, backup and recovery.
