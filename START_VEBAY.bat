@echo off
setlocal
cd /d "%~dp0"
title VEBAY Studio
echo ==========================================
echo   VEBAY STUDIO - LOCAL AI ANIMATION
echo ==========================================
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. Run SETUP_VEBAY.bat first.
  pause
  exit /b 1
)
"%CD%\.venv\Scripts\python.exe" -m backend.launch_studio
if errorlevel 1 (
  echo.
  echo VEBAY Studio failed to start. Review the error above.
  pause
)
endlocal
