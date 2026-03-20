@echo off
echo ========================================
echo Crowd Monitoring System - Quick Start
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher
    pause
    exit /b 1
)

echo [1/4] Checking dependencies...
pip show flask >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    pip install -r requirements.txt
) else (
    echo Dependencies already installed
)

echo.
echo [2/4] Checking configuration...
if not exist config.json (
    echo Creating config.json from template...
    copy config.example.json config.json
    echo Please edit config.json with your settings
)

echo.
echo [3/4] Creating directories...
if not exist snapshots mkdir snapshots
if not exist exports mkdir exports

echo.
echo [4/4] Starting application...
echo.
echo ========================================
echo Application starting...
echo Main Dashboard: http://127.0.0.1:5000
echo Analytics: http://127.0.0.1:5000/analytics
echo ========================================
echo.
echo Press Ctrl+C to stop the server
echo.

python app.py

pause
