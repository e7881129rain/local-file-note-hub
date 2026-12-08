@echo off
cd /d "%~dp0"

echo [1/3] Closing previous instance...
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*streamlit run app.py --server.port 8765*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; Write-Host ('Closed PID ' + $_.ProcessId) }; Start-Sleep 1"

echo [2/3] Opening window when server is ready...
start "" /b powershell -NoProfile -Command "for ($i = 0; $i -lt 60; $i++) { try { Invoke-WebRequest -UseBasicParsing http://localhost:8765/_stcore/health | Out-Null; Start-Process msedge '--app=http://localhost:8765'; break } catch { Start-Sleep 1 } }"

echo [3/3] Starting server...
python -m streamlit run app.py --server.port 8765 --server.address localhost --server.headless true --browser.gatherUsageStats false
pause