@echo off
cd /d "%~dp0"
echo [0/4] Clean previous build output...
for /d %%d in ("dist\*") do rmdir /s /q "%%d"
echo [1/4] Run build script (icon + PyInstaller + Inno Setup)...
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\build.ps1"
echo.
echo Build finished. ExitCode=%ERRORLEVEL%
echo If success, installer is in dist_installer folder.
pause
