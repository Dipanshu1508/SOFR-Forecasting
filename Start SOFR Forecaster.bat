@echo off
setlocal
title SOFR Forecaster
cd /d "%~dp0"
if exist ".venv\installed.txt" goto run
echo First start: installing. This happens once and takes a few minutes.
where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
%PY% -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>nul
if errorlevel 1 goto nopython
%PY% -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -c "import pandas, sklearn, holidays, requests"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -c "import lightgbm"
if errorlevel 1 goto lgb
echo ok> ".venv\installed.txt"
:run
".venv\Scripts\python.exe" app\server.py
if errorlevel 1 pause
exit /b
:nopython
echo.
echo Python 3.11 or newer is needed. Install it from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH", then start this file again.
pause
exit /b 1
:lgb
echo.
echo LightGBM could not load. Install the Microsoft Visual C++ Redistributable (x64)
echo from https://aka.ms/vs/17/release/vc_redist.x64.exe and start this file again.
pause
exit /b 1
:failed
echo.
echo The installation did not finish. Check your internet connection and start this file again.
pause
exit /b 1
