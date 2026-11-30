@echo off
setlocal
cd /d "%~dp0"
title VEBAY Studio Setup
if not exist ".venv\Scripts\python.exe" (
  echo Creating isolated Python environment...
  python -m venv .venv
  if errorlevel 1 goto :fail
)
set "VEBAY_PYTHON=%CD%\.venv\Scripts\python.exe"
echo Installing Python dependencies into .venv...
"%VEBAY_PYTHON%" -m pip install --upgrade pip
if errorlevel 1 goto :fail
"%VEBAY_PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 goto :fail
echo Installing frontend dependencies...
pushd frontend
call npm install
if errorlevel 1 goto :failpop
call npm run build
if errorlevel 1 goto :failpop
popd
"%VEBAY_PYTHON%" -m pip check
if errorlevel 1 goto :fail
echo.
echo Setup completed successfully.
pause
exit /b 0
:failpop
popd
:fail
echo.
echo Setup failed. Review the error above.
pause
exit /b 1
