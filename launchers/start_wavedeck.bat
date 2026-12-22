@echo off
cd /d "%~dp0\.."
set PYTHONPATH=%CD%\core;%CD%

set PY=pythonw.exe
if exist ".venv\Scripts\pythonw.exe" set PY=.venv\Scripts\pythonw.exe
if exist "venv\Scripts\pythonw.exe" set PY=venv\Scripts\pythonw.exe

call "%~dp0stop_wavedeck.bat" > nul 2>&1

start "WaveDeck-Core" /B "%PY%" core\wavedeckd.py %*
timeout /t 2 /nobreak > nul

for %%P in (
    plugins\ft8_decoder.py
    plugins\js8_spots.py
    plugins\qlog_logger.py
    plugins\cw_decoder.py
    plugins\psk_rtty_decoder.py
    plugins\tx_engine.py
    plugins\wideband_skimmer.py
) do (
    if exist "%%P" start "" /B "%PY%" "%%P"
)

timeout /t 1 /nobreak > nul
start "" "http://127.0.0.1:8080"
