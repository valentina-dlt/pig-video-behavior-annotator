@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist "%~dp0launch.py" goto repair
if not exist "%~dp0server.py" goto repair
if not exist "%~dp0.git" goto repair
powershell.exe -NoProfile -Command "$p=Join-Path (Get-Location) '.python-path.txt'; if(Test-Path $p){$exe=(Get-Content -LiteralPath $p -Raw).Trim();if(Test-Path -LiteralPath $exe){& $exe (Join-Path (Get-Location) 'launch.py');exit $LASTEXITCODE}};exit 77"
if not errorlevel 77 goto done
where py >nul 2>nul
if not errorlevel 1 (
 py -3 "%~dp0launch.py"
 goto done
)
where python >nul 2>nul
if not errorlevel 1 (
 python "%~dp0launch.py"
 goto done
)
:repair
if exist "%~dp0Setup-Windows.cmd" (
 call "%~dp0Setup-Windows.cmd"
 goto done
)
echo Application files are missing. Run the latest PiG Annotator setup.
pause
exit /b 1
:done
if errorlevel 1 pause
popd
