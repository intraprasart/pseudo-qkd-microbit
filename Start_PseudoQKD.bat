@echo off
REM  Pseudo-QKD Demonstrator - double-click launcher (Windows)
REM  Mode: real micro:bits (--ble)
REM  Uses a virtual environment (.venv) inside this folder so it never clashes
REM  with other Python installs on the machine.
chcp 65001 >nul
cd /d "%~dp0"
title Pseudo-QKD Demonstrator

echo ==================================================
echo    Pseudo-QKD Demonstrator
echo    Starting (real micro:bit mode)
echo ==================================================
echo.

set "VENV=.venv"
set "PY=%VENV%\Scripts\python.exe"

if exist "%PY%" goto deps

REM --- create the virtual environment: find a Python first ---
set "PYBOOT="
for %%P in (python py) do (
  if not defined PYBOOT where %%P >nul 2>&1 && set "PYBOOT=%%P"
)
if not defined PYBOOT (
  echo [ERROR] Python not found. Install from https://www.python.org/downloads/ ^(tick "Add Python to PATH"^)
  echo.
  pause
  exit /b 1
)
echo Creating virtual environment .venv (first run)...
%PYBOOT% -m venv "%VENV%"
if not exist "%PY%" (
  echo [ERROR] Could not create .venv
  pause
  exit /b 1
)

:deps
REM --- install dependencies into the venv if missing ---
%PY% -c "import fastapi, uvicorn, bleak" >nul 2>&1
if errorlevel 1 (
  echo Installing required libraries ^(first run, may take a minute^)...
  %PY% -m pip install --upgrade pip >nul 2>&1
  %PY% -m pip install -r requirements.txt
  if errorlevel 1 (
    echo [ERROR] Could not install libraries - check your internet connection.
    pause
    exit /b 1
  )
)

REM --- open the browser once the server is up (background helper) ---
start "" /min cmd /c "timeout /t 3 /nobreak >nul & explorer http://127.0.0.1:8000"

echo Server: http://127.0.0.1:8000
echo   - the browser opens automatically when ready
echo   - close this window or press Ctrl-C to stop
echo.
%PY% run.py --ble

echo.
echo Server stopped.
pause
