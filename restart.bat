@echo off
cd /d "%~dp0"
call start.bat restart %*
exit /b %errorlevel%
