@echo off
setlocal
cd /d "%~dp0"
set "TEMP=%CD%\classic\Soma\.local\tmp"
set "TMP=%TEMP%"
set "TMPDIR=%TEMP%"
set "PIP_CACHE_DIR=%TEMP%"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
powershell.exe -NoProfile -NonInteractive -File "%CD%\Trial.ps1" -Cold -Offline
if errorlevel 1 (
    echo Trial incomplete. Keep the directory for review.
    pause
    exit /b 1
)
echo Done. Keep system.json, runs.json and both test directories together.
pause
