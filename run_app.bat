@echo off
echo Starting QC Planner Web App...

:: Start Backend in a new window
echo Starting Backend (FastAPI)...
start "QC Planner Backend" cmd /k "cd web_app\backend && python -m uvicorn main:app --reload --host 0.0.0.0"

:: Start Frontend in a new window
echo Starting Frontend (React)...
start "QC Planner Frontend" cmd /k "cd web_app\frontend && npm run dev"

echo App is launching!
echo Backend: http://localhost:8000
echo Frontend: http://localhost:5173
pause
