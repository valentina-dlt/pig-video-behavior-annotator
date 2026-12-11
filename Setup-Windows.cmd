@echo off
setlocal
set "PIG_SETUP_FILE=%~f0"
powershell.exe -NoProfile -STA -File "%~dp0Install Pig Annotator.ps1"
if errorlevel 1 pause
