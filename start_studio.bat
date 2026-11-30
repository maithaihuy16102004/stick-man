@echo off
setlocal
cd /d "%~dp0"
where python.exe >nul 2>nul
if errorlevel 1 (
  echo Python is required to start the local studio.
  pause
  exit /b 1
)
python -u -m backend.launch_studio
if errorlevel 1 (
  echo.
  echo Studio startup failed. See the error above.
  pause
  exit /b 1
)
endlocal
