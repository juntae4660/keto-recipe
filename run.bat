@echo off
setlocal

set "ROOT=%~dp0"
cd /d "%ROOT%"

set "VENV_PY=%ROOT%.venv\Scripts\python.exe"

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Install Python 3.10 or newer and run this file again.
    pause
    exit /b 1
)

if not exist "%VENV_PY%" (
    echo Creating virtual environment...
    python -m venv "%ROOT%.venv"
    if errorlevel 1 (
        echo Failed to create virtual environment.
        pause
        exit /b 1
    )
)

echo Installing backend dependencies...
"%VENV_PY%" -m pip install -r "%ROOT%requirements.txt"
if errorlevel 1 (
    echo Failed to install dependencies.
    pause
    exit /b 1
)

if not exist "%ROOT%backend\ketorecipe.db" (
    echo Creating initial SQLite database...
    "%VENV_PY%" "%ROOT%backend\seed.py"
    if errorlevel 1 (
        echo Failed to seed database.
        pause
        exit /b 1
    )
)

echo Starting Keto Recipe API at http://127.0.0.1:8000
start "Keto Recipe API" cmd /k ""%VENV_PY%" -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload"

echo Starting frontend at http://127.0.0.1:5500/frontend/
start "Keto Recipe Frontend" cmd /k ""%VENV_PY%" -m http.server 5500 -d "%ROOT%""

timeout /t 2 >nul
start "" "http://127.0.0.1:5500/frontend/"

echo.
echo Servers are starting in separate windows.
echo API docs: http://127.0.0.1:8000/docs
echo Frontend: http://127.0.0.1:5500/frontend/
echo.
pause
