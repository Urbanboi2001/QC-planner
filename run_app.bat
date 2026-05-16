@echo off
echo Starting QC Planner Web App...

:: Change to the directory of this batch script
cd /d "%~dp0"

:: Start Backend in a new window
echo Starting Backend (FastAPI)...
if exist ".venv\Scripts\activate.bat" (
    start "QC Planner Backend" cmd /k "call .venv\Scripts\activate.bat && cd web_app\backend && python -m uvicorn main:app --reload --host 0.0.0.0"
) else (
    start "QC Planner Backend" cmd /k "cd web_app\backend && python -m uvicorn main:app --reload --host 0.0.0.0"
)

:: Start Frontend in a new window
echo Starting Frontend (React)...
start "QC Planner Frontend" cmd /k "cd web_app\frontend && npm run dev"

echo App is launching!
echo Backend:  http://localhost:8000
echo Frontend: http://localhost:5173

:: Wait a brief moment for the React server to bind, then open the browser
echo Waiting for servers to start...
timeout /t 5 /nobreak > nul
start http://localhost:5173

echo.
echo Landing page opened in your default browser.
pause
