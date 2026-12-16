@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m workbench stop
set "rc=%errorlevel%"
if /i not "%~1"=="--no-pause" pause
exit /b %rc%
