@echo off
REM ==========================================================================
REM  GIS-ParcelScope - start the web app on Windows (double-click this file)
REM  First run: creates a local Python environment (.venv) and installs the
REM  packages (needs internet once, about 3-10 minutes). Later runs start fast.
REM ==========================================================================
setlocal
cd /d "%~dp0"
title GIS-ParcelScope web app
echo.
echo  GIS-ParcelScope - A GIS and ML-Based Land Parcel Valuation System
echo  CME434 Geographic Information Systems - Karabuk University
echo.

if not exist "src\features.py" goto notrepo
if not exist "data\rasters\ndvi.tif" goto notrepo

set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul
if errorlevel 1 (
  echo  [ERROR] Python 3.12 or newer was not found.
  echo  Install Python 3.12 or 3.13 from https://www.python.org/downloads/windows/
  echo  and tick "Add python.exe to PATH" during the installation. Then run this file again.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo  [1/3] Creating the Python environment in .venv ...
  %PY% -m venv .venv
  if errorlevel 1 goto fail
)

if not exist ".venv\packages_installed.txt" (
  echo  [2/3] Installing packages - first run only, please wait ...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r app\requirements.txt
  if errorlevel 1 goto fail
  echo installed> ".venv\packages_installed.txt"
)

echo  [3/3] Starting the app ...
echo  The browser opens at http://localhost:8501 (first start takes about 30 seconds).
echo  Keep this window open while you use the app. Close it to stop the app.
start "" cmd /c "timeout /t 8 >nul & start http://localhost:8501"
".venv\Scripts\python.exe" -m streamlit run app\streamlit_app.py --server.headless true --server.port 8501
goto end

:notrepo
echo  [ERROR] This folder is not the complete GIS-ParcelScope repository.
echo  run.bat must be in the repository root, next to the folders app, data, src and models.
echo  Download the whole repository: GitHub page - green "Code" button - "Download ZIP",
echo  unzip it and double-click run.bat in that folder.
pause
exit /b 1

:fail
echo.
echo  [ERROR] The installation failed. Check the internet connection and try again.
echo  If it fails again, delete the .venv folder and run this file once more.
pause
exit /b 1

:end
endlocal
