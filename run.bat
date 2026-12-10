@echo off
cd /d "%~dp0"
echo Starting Desktop Calendar (source mode)...
".venv\Scripts\python.exe" main.py
echo.
echo ExitCode=%ERRORLEVEL%
pause
