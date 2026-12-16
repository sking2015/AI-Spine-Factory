@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m workbench status
set "rc=%errorlevel%"
if /i not "%~1"=="--no-pause" pause
exit /b %rc%
