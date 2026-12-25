@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python environment...
    python -m venv .venv
    if errorlevel 1 goto setup_failed
)

if not exist ".venv\Scripts\uvicorn.exe" (
    echo Installing dependencies...
    ".venv\Scripts\python.exe" -m pip install -r "%~dp0..\requirements.txt"
    if errorlevel 1 goto setup_failed
)

cd /d "%~dp0backend"
echo  * Running on http://127.0.0.1:8000
echo Press CTRL+C to quit
"%~dp0.venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port 8000 --access-log
exit /b %errorlevel%

:setup_failed
echo.
echo Setup failed. Check that Python is installed and available on PATH.
pause
exit /b 1
