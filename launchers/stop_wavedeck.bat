@echo off
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python' -and $_.CommandLine -match 'wavedeck-os|wavedeckd\.py|ft8_decoder|cw_decoder|js8_spots|qlog_logger|psk_rtty|tx_engine|wideband_skimmer' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
echo WaveDeck OS stopped.
