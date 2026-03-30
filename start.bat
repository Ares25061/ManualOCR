@echo off
setlocal

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Local virtual environment was not found.
    echo Run setup.bat first.
    exit /b 1
)

if not exist ".env" (
    echo Local .env was not found. Creating it from .env.example...
    copy /Y ".env.example" ".env" >nul
)

call ".venv\Scripts\python.exe" app.py
set "EXIT_CODE=%errorlevel%"

endlocal & exit /b %EXIT_CODE%
