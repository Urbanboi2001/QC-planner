@echo off
echo ===================================================
echo   Add Windows Firewall Rule for QC Planner (Port 8000)
echo ===================================================
echo.
echo This must be run as Administrator.
echo.

net session >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo ERROR: Please right-click and Run as Administrator.
    pause
    exit /b 1
)

netsh advfirewall firewall add rule name="QC Planner - Port 8000" dir=in action=allow protocol=TCP localport=8000 profile=domain,private

if %ERRORLEVEL% neq 0 (
    echo Firewall rule creation failed!
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo SUCCESS! Port 8000 is now open for inbound connections.
echo Other PCs on the network can now access QC Planner.
echo.
echo To find this PC's IP address, run:  ipconfig
echo Then share:  http://YOUR_IP:8000
echo.
pause
