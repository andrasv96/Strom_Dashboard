@echo off
setlocal
title Strom-Dashboard
cls
echo ==================================================
echo                 Strom-Dashboard
echo ==================================================
echo Dashboard wird gestartet...
echo Lokale Adresse: http://127.0.0.1:8501
echo Bitte dieses Fenster fuer den laufenden Betrieb offen lassen.
echo.
cd /d "%~dp0"

set "PYTHON=%~dp0.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3 -m venv "%~dp0.venv"
    ) else (
        where python >nul 2>nul
        if errorlevel 1 goto python_missing
        python -m venv "%~dp0.venv"
    )
    if errorlevel 1 goto setup_failed
)

"%PYTHON%" -c "import sys; raise SystemExit(sys.version_info < (3, 10))" >nul 2>nul
if errorlevel 1 goto python_version_missing

"%PYTHON%" -c "import streamlit, pandas, plotly, requests" >nul 2>nul
if errorlevel 1 (
    echo Installing dashboard dependencies...
    "%PYTHON%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 goto setup_failed
)

"%PYTHON%" -m streamlit run "%~dp0app.py" --server.address 127.0.0.1 --server.headless false --server.showEmailPrompt false
if errorlevel 1 goto run_failed
exit /b 0

:python_missing
echo Python 3 was not found. Install Python 3.10 or newer and try again.
pause
exit /b 1

:python_version_missing
echo Python 3.10 or newer is required. Install it and try again.
pause
exit /b 1

:setup_failed
echo Dashboard setup failed. Check your internet connection and try again.
pause
exit /b 1

:run_failed
echo The dashboard could not be started.
pause
exit /b 1
