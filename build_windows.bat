@echo off
setlocal
cd /d "%~dp0"
title ServerEtcher - Windows Builder

echo.
echo  SERVERETCHER 1.0.0 - BUILD 359
echo  =========================================
where py >nul 2>nul
if errorlevel 1 (echo Python Launcher not found. Install Python 3.11 x64. & pause & exit /b 1)
py -3.11 -c "import sys,struct; assert sys.version_info[:2] == (3,11) and struct.calcsize('P') == 8" >nul 2>nul
if errorlevel 1 (echo Python 3.11 x64 is required. Install it and retry. & pause & exit /b 1)
if not exist .venv (py -3.11 -m venv .venv)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 goto failed
python -m pip install -r requirements.txt
if errorlevel 1 goto failed
python -m PyInstaller --noconfirm --clean --windowed --name ServerEtcher-1.0.0-Build359 --icon serveretcher.ico --add-data "assets;assets" --collect-all flet --hidden-import app.server_manager --hidden-import app.hosting_manager --hidden-import app.monitor --hidden-import app.config run.py
if errorlevel 1 goto failed
echo.
echo BUILD COMPLETE: dist\ServerEtcher-1.0.0-Build359\
echo Copy the complete output folder to another Windows PC.
pause
exit /b 0
:failed
echo BUILD FAILED. Review the error above.
pause
exit /b 1
