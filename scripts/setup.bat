@echo off
rem One-time setup: Python venv + backend deps, frontend deps + production build.
setlocal
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment in .venv ...
    py -3 -m venv .venv || python -m venv .venv || goto :error
)

echo Installing backend dependencies ...
".venv\Scripts\python.exe" -m pip install -r backend\requirements-dev.txt || goto :error

echo Installing frontend dependencies ...
call npm.cmd --prefix frontend install || goto :error

echo Building frontend ...
call npm.cmd --prefix frontend run build || goto :error

echo.
echo Setup complete. Start the app with scripts\start_job_radar.bat
exit /b 0

:error
echo [ERROR] Setup failed. See the messages above.
exit /b 1
