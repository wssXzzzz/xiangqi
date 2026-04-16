@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "PORT=%~1"
if "%PORT%"=="" set "PORT=8000"
set "HOST=0.0.0.0"

cd /d "%SCRIPT_DIR%"

where py >nul 2>nul
if %errorlevel%==0 (
  set "PYTHON_CMD=py -3"
) else (
  where python >nul 2>nul
  if %errorlevel%==0 (
    set "PYTHON_CMD=python"
  ) else (
    echo Python 3 was not found. Please install Python 3 first.
    echo.
    pause
    exit /b 1
  )
)

echo Starting Xiangqi server...
echo Local:  http://127.0.0.1:%PORT%
echo LAN:    http://your-ip:%PORT%
echo.

call %PYTHON_CMD% server.py --host %HOST% --port %PORT%

echo.
echo Server stopped.
pause
