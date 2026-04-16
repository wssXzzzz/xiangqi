@echo off
setlocal EnableDelayedExpansion

set "PORT=%~1"
if "%PORT%"=="" set "PORT=8000"

call :collect_pids

if not defined PIDS (
  echo No listening Xiangqi server was found on port %PORT%.
  echo.
  pause
  exit /b 0
)

echo Stopping Xiangqi server on port %PORT%...
for %%P in (%PIDS%) do (
  taskkill /PID %%P /T >nul 2>nul
)
timeout /t 1 /nobreak >nul

call :collect_pids
if defined PIDS (
  echo The server is still running. Trying a force stop...
  for %%P in (%PIDS%) do (
    taskkill /F /PID %%P /T >nul 2>nul
  )
  timeout /t 1 /nobreak >nul
  call :collect_pids
)

if defined PIDS (
  echo Unable to stop every process on port %PORT%.
) else (
  echo Xiangqi server stopped.
)

echo.
pause
exit /b 0

:collect_pids
set "PIDS="

for /f %%P in ('powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort %PORT% -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique" 2^>nul') do (
  set "PIDS=!PIDS! %%P"
)
if defined PIDS goto :eof

for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%PORT% .*LISTENING"') do (
  set "PIDS=!PIDS! %%P"
)
if defined PIDS goto :eof

for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%PORT% .*侦听"') do (
  set "PIDS=!PIDS! %%P"
)
goto :eof
