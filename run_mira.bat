@echo off
title Start backend services
echo Starting setup...

REM Ga naar root van project
cd /d "%~dp0"

REM Virtual environment aanmaken als die niet bestaat
if not exist ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
)

REM Virtual environment activeren
call .venv\Scripts\activate

echo Installing dependencies...
pip install --upgrade pip
pip install -r requirements.txt

echo Starting backend services...

REM Start FastAPI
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

REM Start Flask op de achtergrond, zonder nieuw venster
cd /d "%~dp0backend\webappbackend"
start /b python app.py

REM Open website
start http://127.0.0.1:5000

echo All services started!
pause