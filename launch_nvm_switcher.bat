@echo off
setlocal
set "SCRIPT=%~dp0nvm_switcher.pyw"

net session >nul 2>nul
if not %errorlevel%==0 (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%SCRIPT%"
) else (
    start "" python "%SCRIPT%"
)
