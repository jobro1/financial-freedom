@echo off
title Start MIRA Backend
echo ================================
echo Starting MIRA environment...
echo ================================

REM Ga naar root van project
cd /d "%~dp0"

REM =========================
REM Kill processen op poorten
REM =========================
echo Checking ports...

echo Killing processes on port 8000...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000') do (
    taskkill /F /PID %%a >nul 2>&1
)

echo Killing processes on port 5000...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :5000') do (
    taskkill /F /PID %%a >nul 2>&1
)

REM =========================
REM Virtual environment setup
REM =========================
if not exist ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
)

call .venv\Scripts\activate

echo Installing dependencies...
pip install --upgrade pip >nul
pip install -r requirements.txt >nul

REM =========================
REM Start FastAPI
REM =========================
echo Starting FastAPI...
cd /d "%~dp0backend\LLM"
start /b python main.py

echo Waiting for FastAPI to start...

:wait_fastapi
netstat -an | find ":8000" >nul
if errorlevel 1 (
    timeout /t 1 >nul
    goto wait_fastapi
)

echo FastAPI is running!

REM =========================
REM Start Flask
REM =========================
echo Starting Flask frontend...
cd /d "%~dp0backend\webappbackend"
start /b python app.py

REM =========================
REM Open browser
REM =========================
echo Opening browser...
start http://127.0.0.1:5000

echo ================================
echo All services started!
echo ================================
pause