@echo off
title Start backend services
echo Starting backend services...

REM Start FastAPI (achtergrond)
cd /d "%~dp0backend\LLM"
start /b python main.py

REM Even wachten tot FastAPI draait
timeout /t 2 >nul

REM Start Flask frontend
cd /d "%~dp0backend\webappbackend"
start /b python app.py

REM Wachten tot Flask is opgestart
timeout /t 3 >nul

REM Open website in browser
start http://127.0.0.1:5000

echo All services started and website opened!
pause