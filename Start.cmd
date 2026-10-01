@echo off
cd /d "%~dp0"
if exist "dist\YT-DW\YT-DW.exe" (
    start "" "dist\YT-DW\YT-DW.exe"
    exit /b
)
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "main.py"
    exit /b
)
echo Run Setup.ps1 first.
pause
