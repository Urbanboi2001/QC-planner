@echo off
echo ===================================================
echo   QC Planner - SINGLE FILE Executable Builder
echo ===================================================
echo.

:: Change to the directory of this batch script
cd /d "%~dp0"

echo [1/3] Building React Frontend...
cd web_app\frontend
call npm install
if %ERRORLEVEL% neq 0 (
    echo npm install failed!
    pause
    exit /b %ERRORLEVEL%
)
call npm run build
if %ERRORLEVEL% neq 0 (
    echo Frontend build failed!
    pause
    exit /b %ERRORLEVEL%
)
cd ..\..
echo Frontend build complete.
echo.

echo [2/3] Installing Python Dependencies...
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
) else (
    echo WARNING: .venv not found. Using system Python.
)
pip install -r web_app\backend\requirements.txt
pip install pyinstaller
echo.

echo [3/3] Packaging with PyInstaller (OneFile Mode)...
cd web_app\backend
if exist "build" rd /s /q "build"
if exist "dist\QC_Planner_Standalone.exe" del /f /q "dist\QC_Planner_Standalone.exe"

pyinstaller --noconfirm QC_Planner_onefile.spec

if %ERRORLEVEL% neq 0 (
    echo PyInstaller build failed!
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo ===================================================
echo BUILD COMPLETE!
echo ===================================================
echo Your single-file executable application is located at:
echo %~dp0web_app\backend\dist\QC_Planner_Standalone.exe
echo.
echo Important Notes:
echo - This is a standalone file that contains the Python backend and the React frontend.
echo - You must place this EXE in a folder where it has read/write permissions.
echo - When run for the first time, it will automatically create a blank 'qc_planner.db' 
echo   database file in the exact same folder where the EXE is located.
echo - If you want to use existing data, copy your current 'qc_planner.db' and place it 
echo   next to the new EXE before running it.
echo.
pause
