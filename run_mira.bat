@echo off
echo Starting backend services...

REM Start FastAPI (LLM backend)
start cmd /k "cd backend\LLM && python main.py"

REM Kleine delay zodat FastAPI eerst opstart
timeout /t 2 >nul

REM Start Flask frontend
start cmd /k "cd backend\webappbackend && python app.py"

echo All services started!
pause