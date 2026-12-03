@echo off
REM ============================================================
REM  setup_game.bat - one-time setup for each team member
REM  1. Copies your installed SuperTux into game\
REM     (run it again after updating SuperTux to refresh the copy)
REM  2. Installs the Python packages the generators need
REM ============================================================
cd /d "%~dp0"

set "PY=python"
where python >nul 2>nul || set "PY=py"

set "SRC=C:\Program Files\SuperTux"
if not exist "%SRC%\bin\supertux2.exe" (
    echo Could not find SuperTux in "%SRC%".
    echo Install the latest SuperTux from https://www.supertux.org/download.html and run this again.
    pause
    exit /b 1
)
echo Copying the game into game\ (your generated levels in game\user are kept) ...
robocopy "%SRC%" "game" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (
    echo Copy failed.
    pause
    exit /b 1
)

:deps
echo Installing Python packages...
%PY% -m pip install -r pcg\requirements.txt
echo Learning the look of the official levels...
%PY% -m pcg.style.learn
echo.
echo Setup complete. Double-click play.bat to generate and play a level.
pause
