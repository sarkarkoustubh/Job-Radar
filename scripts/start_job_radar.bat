@echo off
setlocal
cd /d "%~dp0.."

set "PYTHONPATH=%CD%\backend"
set "JOB_RADAR_URL=http://127.0.0.1:8000"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Python virtual environment not found at "%CD%\.venv\Scripts\python.exe". Run scripts\setup.bat first.
    pause
    exit /b 1
)

echo ============================================================
echo   Job Radar - Recruitment Scanner ^& Eligibility Engine
echo   Opening: %JOB_RADAR_URL%
echo   API Docs: %JOB_RADAR_URL%/docs
echo   Press Ctrl+C to stop the server.
echo ============================================================

if /I not "%~1"=="--no-browser" (
    start "" cmd /c "timeout /t 2 /nobreak >nul & start "" %JOB_RADAR_URL%"
)

".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
