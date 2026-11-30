@echo off
setlocal
cd /d "%~dp0"
title VEBAY Studio System Check
if not exist ".venv\Scripts\python.exe" (
  echo MISSING .venv - run SETUP_VEBAY.bat first.
  pause
  exit /b 1
)
set "VEBAY_PYTHON=%CD%\.venv\Scripts\python.exe"
echo Python:
"%VEBAY_PYTHON%" --version
echo.
echo Node and npm:
node --version
npm --version
echo.
echo FFmpeg and FFprobe:
where ffmpeg
where ffprobe
echo.
echo Blender portable:
if exist "tools\blender-portable\blender-5.3.0-windows-x64\blender.exe" (echo READY) else (echo MISSING)
echo.
echo Backend import and dependency status:
"%VEBAY_PYTHON%" -m pip check
if errorlevel 1 exit /b 1
"%VEBAY_PYTHON%" -c "from backend.local_studio_api import initialize,dependency_status; initialize(); import json; print(json.dumps(dependency_status(),indent=2,ensure_ascii=False))"
echo.
echo Frontend build:
if exist "frontend\dist\index.html" (echo READY) else (echo MISSING - run SETUP_VEBAY.bat)
pause
endlocal
