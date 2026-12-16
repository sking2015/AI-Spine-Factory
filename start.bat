@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
if not exist "workbench\dist\index.html" goto setup
".venv\Scripts\python.exe" -c "import fastapi,uvicorn,python_multipart" >nul 2>&1 || goto setup
".venv\Scripts\python.exe" -m workbench %*
if errorlevel 1 pause
exit /b
:setup
echo Run install.bat once before starting the workbench.
pause
exit /b 1

