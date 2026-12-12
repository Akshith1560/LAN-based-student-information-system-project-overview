@echo off
setlocal
cd /d "%~dp0"
"runtime\python.exe" "portable_start.py" --local
pause
