@echo off
REM ============================================================
REM  run_tests.bat - checks the generator still works
REM  (file format, playability, GA targets, every level loads,
REM   and that fixed settings still give exactly the same levels)
REM ============================================================
cd /d "%~dp0"

set "PY=python"
where python >nul 2>nul || set "PY=py"

%PY% -c "import pytest" 2>nul || %PY% -m pip install -r pcg\requirements.txt
%PY% -m pytest pcg\tests -q
pause
