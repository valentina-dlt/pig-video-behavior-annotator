@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import sys; assert sys.version_info >= (3,9)" >nul 2>nul
  if not errorlevel 1 (
    py -3 launch.py
    if errorlevel 1 pause
    exit /b
  )
)
python -c "import sys; assert sys.version_info >= (3,9)" >nul 2>nul
if errorlevel 1 (
  echo Python 3.9 or newer is required. Run Install Pig Annotator.bat first.
  pause
  exit /b 1
)
python launch.py
if errorlevel 1 pause
