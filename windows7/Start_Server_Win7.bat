@echo off
REM  Pseudo-QKD Demonstrator - Windows 7 server (USB serial edition)
REM  Double-click to run. Creates a local .venv on first run and installs pyserial.
chcp 65001 >nul
cd /d "%~dp0"
title Pseudo-QKD Server (Windows 7 / USB)

echo ==================================================
echo    Pseudo-QKD Demonstrator - Windows 7 (USB)
echo ==================================================
echo.

set "VENV=.venv"
set "PY=%VENV%\Scripts\python.exe"

if exist "%PY%" goto deps

REM --- find a Python to build the venv (Windows 7 = use Python 3.8) ---
set "PYBOOT="
for %%P in (python py) do if not defined PYBOOT where %%P >nul 2>&1 && set "PYBOOT=%%P"
if not defined PYBOOT (
  echo [ERROR] Python not found.
  echo Windows 7 needs Python 3.8 ^(the last version that supports Win7^):
  echo   https://www.python.org/downloads/release/python-3810/
  echo Install it, tick "Add Python to PATH", then run this again.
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
%PY% -c "import serial" >nul 2>&1
if errorlevel 1 (
  echo Installing pyserial ^(first run, needs internet^)...
  %PY% -m pip install --upgrade pip >nul 2>&1
  %PY% -m pip install pyserial
  if errorlevel 1 (
    echo [ERROR] Could not install pyserial - check your internet connection.
    pause
    exit /b 1
  )
)

echo.
echo Plug BOTH micro:bits into USB (they should show A and B).
echo The browser will open at http://127.0.0.1:8000
echo Close this window or press Ctrl-C to stop.
echo.
%PY% server_win7.py

echo.
echo Server stopped.
pause
