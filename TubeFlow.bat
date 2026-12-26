@echo off
chcp 65001 >nul
setlocal
set "ROOT=%~dp0"
set "PYW=%ROOT%.venv\Scripts\pythonw.exe"
set "PY=%ROOT%.venv\Scripts\python.exe"
set "APP=%ROOT%app\main.py"
set "REQS=%ROOT%app\requirements.txt"

if exist "%PYW%" goto launch_gui
if exist "%PY%" goto launch_cli

echo ============================================================
echo   TubeFlow - First-Time Setup
echo ============================================================
echo.
echo Creating virtual environment and installing dependencies...
echo This only runs once and may take a minute or two.
echo.

set "SYS_PY="
where python >nul 2>nul
if %errorlevel% equ 0 set "SYS_PY=python"
if defined SYS_PY goto create_venv

where py >nul 2>nul
if %errorlevel% equ 0 set "SYS_PY=py -3"
if defined SYS_PY goto create_venv

echo [ERROR] Python 3 was not found on your system.
echo.
echo Please install Python 3.10 or newer from:
echo   https://www.python.org/downloads/
echo.
echo IMPORTANT: Check the box "Add Python to PATH" during installation.
echo.
pause
exit /b 1

:create_venv
%SYS_PY% -m venv "%ROOT%.venv"
if %errorlevel% neq 0 (
    echo [ERROR] Failed to create the virtual environment.
    pause
    exit /b 1
)

echo Upgrading pip...
"%PY%" -m pip install --upgrade pip >nul 2>nul

echo Installing TubeFlow dependencies from app\requirements.txt...
"%PY%" -m pip install -r "%REQS%"
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Failed to install dependencies. Check your internet connection and try again.
    pause
    exit /b 1
)

echo.
echo Setup complete! Launching TubeFlow...
timeout /t 1 >nul
if exist "%PYW%" goto launch_gui
goto launch_cli

:launch_gui
start "" "%PYW%" "%APP%"
exit /b 0

:launch_cli
start "" "%PY%" "%APP%"
exit /b 0
