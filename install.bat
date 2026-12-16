@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
".venv\Scripts\python.exe" -m pip install -r workbench\requirements.txt || goto fail
cd workbench
call npm ci --no-audit --no-fund || goto fail
call npm run build || goto fail
echo Ready. Double-click start.bat.
pause
exit /b 0
:fail
echo Installation failed. Check Python, Node.js and network access.
pause
exit /b 1

