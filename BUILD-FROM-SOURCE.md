# Build Tectum Standard Portable 1.3.0-rc.5

**VERSION.txt** records the development revision used for this snapshot. The archive contains the original application code and public build scripts. The pinned upstream runtime is described in **docs/PORTABLE.md** and **src/portable/pyodide.sha256**. Original CFIHOS Extended data and import profiles are supplied separately on their applicable terms.

The verification used Python 3.14.7 x64, Pyodide 314.0.7 and the pinned pure-Python packages listed in **requirements.txt**. Prepare the six Pyodide runtime files listed in **src/portable/pyodide.sha256**, and locally install openpyxl, XlsxWriter and et_xmlfile from the pinned wheels into a directory named PACKAGES. Take **THIRD-PARTY-NOTICES-Portable.txt** from the main release archive.

```powershell
python -B tools/build_portable.py --pyodide RUNTIME --packages PACKAGES --third-party-notices THIRD-PARTY-NOTICES-Portable.txt --output "Tectum Standard Portable.html"
```

Replace RUNTIME and PACKAGES with the corresponding local directory paths. Open the resulting HTML directly from disk. The browser runtime's corresponding upstream source is distributed separately in **Portable-third-party-sources.zip**.

The optional Server binary comes from the earlier 1.3.0-rc.3 revision. Use the separately included RC3 application source ZIP to inspect or rebuild that binary.
