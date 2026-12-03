@echo off
REM ============================================================
REM  play.bat - opens the PCG level generator window
REM  (sliders for difficulty, length, enemies, pits, hills, coins,
REM   power-ups, checkpoints, scenery, theme and time of day)
REM ============================================================
cd /d "%~dp0"

set "PY=python"
where python >nul 2>nul || set "PY=py"

if not exist "game\bin\supertux2.exe" (
    echo The game is not set up yet. Running setup_game.bat first...
    call setup_game.bat
)

%PY% -c "import deap, PIL" 2>nul || %PY% -m pip install -r pcg\requirements.txt

%PY% -m pcg.tools.launcher
if errorlevel 1 (
    echo.
    echo The generator window closed with an error - see the message above.
    pause
)
