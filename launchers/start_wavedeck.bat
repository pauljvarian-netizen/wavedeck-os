@echo off
cd /d "%~dp0\.."
set PYTHONPATH=%CD%\core;%CD%

set DAEMON=wavedeckd.py
if exist "core\wavedeckd.py" set DAEMON=core\wavedeckd.py

if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" %DAEMON%
) else if exist "venv\Scripts\pythonw.exe" (
    start "" "venv\Scripts\pythonw.exe" %DAEMON%
) else (
    start "" pythonw %DAEMON%
)

timeout /t 2 /nobreak > nul
start "" "http://127.0.0.1:8080"
