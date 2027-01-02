@echo off
setlocal
cd /d "%~dp0"
title WaveDeck OS - Windows 10/11 One-Click Setup

echo ==================================================
echo   WaveDeck OS - Windows Setup ^& Launcher
echo ==================================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [!] Python 3 was not found on this PC.
    echo     Installing Python 3.12 via winget...
    winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
    echo.
    echo [!] Please CLOSE this window and double-click install_windows.bat again so Windows reloads Python.
    pause
    exit /b 1
)

if not exist "venv\Scripts\python.exe" (
    echo [1/3] Creating local Python environment...
    python -m venv venv
)

echo [2/3] Installing required packages...
call venv\Scripts\activate.bat
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

echo [3/3] Unblocking extracted files ^& creating Desktop shortcut...
powershell -NoProfile -Command "Get-ChildItem -Path '%CD%' -Recurse | Unblock-File -ErrorAction SilentlyContinue"
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\WaveDeck OS.lnk'); $s.TargetPath = '%CD%\launchers\start_wavedeck_silent.vbs'; $s.WorkingDirectory = '%CD%'; $s.Save()"

echo.
echo Setup complete! Launching WaveDeck OS in your browser...
start "" wscript.exe "%CD%\launchers\start_wavedeck_silent.vbs"
exit /b 0
