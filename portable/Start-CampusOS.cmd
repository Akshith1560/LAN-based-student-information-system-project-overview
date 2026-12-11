@echo off
setlocal
cd /d "%~dp0"
echo CampusOS portable LAN demo - synthetic data only.
echo Only use a network and PC you have permission to use.
echo For LAN mode use an isolated Ethernet switch, disconnect unrelated networks,
echo and ask IT to allow the chosen port if blocked.
choice /C YN /M "Start LAN server"
if errorlevel 2 exit /b 0
"runtime\python.exe" "portable_start.py" %*
if errorlevel 1 echo Startup failed. See the error above and the guide.
pause
