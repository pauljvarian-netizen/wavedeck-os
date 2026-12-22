@echo off
setlocal EnableDelayedExpansion
title WaveDeck OS - Windows 10/11 One-Click Setup
cd /d "%~dp0\.."

echo ========================================================
echo   WaveDeck OS - Windows 10 / 11 One-Click Setup
echo ========================================================
echo.

where winget >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] winget was not found. Please install App Installer from the Microsoft Store and re-run.
    pause
    exit /b 1
)

echo [1/4] Checking Python 3.12, Git, and WSJT-X (jt9.exe)...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo   - Installing Python 3.12 via winget...
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
) else (
    echo   - Python already installed.
)

git --version >nul 2>&1
if %errorlevel% neq 0 (
    echo   - Installing Git via winget...
    winget install -e --id Git.Git --accept-package-agreements --accept-source-agreements
) else (
    echo   - Git already installed.
)

if not exist "C:\WSJT\wsjtx\bin\jt9.exe" (
    echo   - Installing WSJT-X ^(for native jt9.exe FT8/FT4 decoder^) via winget...
    winget install -e --id JoeTaylor.WSJT-X --accept-package-agreements --accept-source-agreements
) else (
    echo   - WSJT-X ^(jt9.exe^) already installed.
)

:: Refresh PATH in current session so newly installed Python is found immediately
for /f "tokens=2*" %%A in ('reg query "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment" /v Path 2^>nul') do set "SYS_PATH=%%B"
for /f "tokens=2*" %%A in ('reg query "HKCU\Environment" /v Path 2^>nul') do set "USR_PATH=%%B"
set "PATH=%SYS_PATH%;%USR_PATH%;%LocalAppData%\Programs\Python\Python312;%LocalAppData%\Programs\Python\Python312\Scripts"

echo.
echo [2/4] Creating Python virtual environment & installing dependencies...
if not exist "venv\Scripts\python.exe" (
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] Could not create venv. Please close this window and double-click setup_windows.bat once more to reload PATH.
        pause
        exit /b 1
    )
)
call "venv\Scripts\activate.bat"
python -m pip install --upgrade pip >nul 2>&1
pip install -r requirements.txt

echo.
echo [3/4] Creating WaveDeck OS Desktop shortcut...
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\WaveDeck OS.lnk'); $s.TargetPath = 'wscript.exe'; $s.Arguments = '\"' + (Resolve-Path 'launchers\start_wavedeck_silent.vbs').Path + '\"'; $s.WorkingDirectory = (Get-Location).Path; $s.Description = 'Launch WaveDeck OS Glass Cockpit'; $s.Save()"

echo.
echo [4/4] Setup complete!
echo   * Desktop shortcut created: WaveDeck OS
echo   * Note for Dual-Boot Linux/Windows users: see README.md for UTC hardware clock sync.
echo.
set /p LAUNCH_NOW="Launch WaveDeck OS now? [Y/n]: "
if /i "%LAUNCH_NOW%"=="" set LAUNCH_NOW=Y
if /i "%LAUNCH_NOW%"=="Y" (
    call "launchers\start_wavedeck.bat"
)
