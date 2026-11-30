@echo off
setlocal
cd /d "%~dp0"
echo Stopping VEBAY Studio backend on localhost...
powershell -NoProfile -Command "$targets = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*backend.local_studio_api*' }; foreach ($p in $targets) { Stop-Process -Id $p.ProcessId -Force; Write-Host ('Stopped PID ' + $p.ProcessId) }"
echo Done.
endlocal
