@echo off
setlocal EnableExtensions
cd /d "%~dp0"

title ServerEtcher Premium Builder
color 0A
cls

set "APP_NAME=ServerEtcher"
set "APP_VERSION=1.0.0"
set "BUILD=361"
set "DIST_NAME=ServerEtcher-1.0.0-Build361"
set "OUTPUT=Release"
set "PYTHON_EXE="
set "ISCC="

echo.
echo  ==================================================
echo        SERVERETCHER PREMIUM BUILD SYSTEM
echo        VERSION  %APP_VERSION%
echo        BUILD    %BUILD%
echo  ==================================================
echo.

echo [1/10] Checking project files...

for %%F in (run.py requirements.txt serveretcher.ico installer.iss) do (
    if not exist "%%F" (
        echo ERROR: Missing %%F
        goto failed
    )
)

if not exist "assets\installer\wizard-banner.bmp" (
    echo ERROR: Missing wizard-banner.bmp
    goto failed
)

if not exist "assets\installer\wizard-small.bmp" (
    echo ERROR: Missing wizard-small.bmp
    goto failed
)

echo.
echo [2/10] Checking Python 3.13 x64...

where py >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python Launcher not found.
    goto failed
)

py -3.13 -c "import sys,struct; assert sys.version_info[:2] == (3,13); assert struct.calcsize('P') == 8"
if errorlevel 1 (
    echo ERROR: Python 3.13 x64 is required.
    py -0p
    goto failed
)

for /f "delims=" %%P in ('py -3.13 -c "import sys; print(sys.executable)"') do set "PYTHON_EXE=%%P"

echo Python: %PYTHON_EXE%

echo.
echo [3/10] Preparing virtual environment...

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys; assert sys.version_info[:2] == (3,13)" >nul 2>nul
    if errorlevel 1 (
        echo Recreating incompatible virtual environment...
        rmdir /s /q ".venv"
    )
)

if not exist ".venv\Scripts\python.exe" (
    "%PYTHON_EXE%" -m venv .venv
    if errorlevel 1 goto failed
)

set "VENV_PY=%CD%\.venv\Scripts\python.exe"

echo.
echo [4/10] Installing dependencies...

"%VENV_PY%" -m pip install --upgrade pip setuptools wheel
if errorlevel 1 goto failed

"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed

"%VENV_PY%" -m pip install --upgrade pyinstaller
if errorlevel 1 goto failed

echo.
echo [5/10] Searching for Inno Setup...

if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
    set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
)

if not defined ISCC (
    if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" (
        set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
    )
)

if not defined ISCC (
    echo ERROR: Inno Setup 6 not found.
    echo Install Inno Setup 6 and retry.
    goto failed
)

echo Found: %ISCC%

echo.
echo [6/10] Cleaning old build files...

if exist build rmdir /s /q build
if exist "dist\%DIST_NAME%" rmdir /s /q "dist\%DIST_NAME%"
if exist "%OUTPUT%" rmdir /s /q "%OUTPUT%"

mkdir "%OUTPUT%"
if errorlevel 1 goto failed

echo.
echo [7/10] Building application...

"%VENV_PY%" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onedir ^
    --name "%DIST_NAME%" ^
    --icon "serveretcher.ico" ^
    --add-data "assets;assets" ^
    --collect-all flet ^
    --hidden-import app.server_manager ^
    --hidden-import app.hosting_manager ^
    --hidden-import app.monitor ^
    --hidden-import app.config ^
    --hidden-import app.plugin_studio ^
    --hidden-import app.updater ^
    run.py

if errorlevel 1 goto failed

if not exist "dist\%DIST_NAME%\%DIST_NAME%.exe" (
    echo ERROR: Application EXE was not generated.
    goto failed
)

echo.
echo [8/10] Compiling installer...

"%ISCC%" ^
    /DAppVersion="%APP_VERSION%" ^
    /DBuildNumber="%BUILD%" ^
    /DAppFolder="%DIST_NAME%" ^
    "installer.iss"

if errorlevel 1 goto failed

echo.
echo [9/10] Verifying installer...

set "SETUP_FILE=%OUTPUT%\ServerEtcher-Setup-%APP_VERSION%-Build%BUILD%.exe"

if not exist "%SETUP_FILE%" (
    echo ERROR: Setup file was not generated.
    goto failed
)

echo.
echo [10/10] Generating SHA256...

certutil -hashfile "%SETUP_FILE%" SHA256 > "%OUTPUT%\SHA256.txt"
if errorlevel 1 goto failed

echo.
echo  ==================================================
echo              BUILD SUCCESSFUL
echo  ==================================================
echo.
echo  Setup: %SETUP_FILE%
echo  SHA256: %OUTPUT%\SHA256.txt
echo.
pause
exit /b 0

:failed
echo.
echo  ==================================================
echo                  BUILD FAILED
echo  ==================================================
echo.
echo Check the error messages above.
pause
exit /b 1