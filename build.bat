@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 (
    echo cannot enter project directory
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build.ps1"
set "code=%errorlevel%"

if not "%code%"=="0" (
    echo build failed with code %code%
    pause
)

exit /b %code%
