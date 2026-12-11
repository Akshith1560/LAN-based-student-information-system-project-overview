@echo off
setlocal
cd /d "%~dp0"
echo Stop CampusOS before using recovery. Use fictional records only.
"runtime\python.exe" "portable_start.py" --recovery
pause
