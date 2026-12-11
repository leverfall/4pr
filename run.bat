@echo off
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if errorlevel 1 (
    py -3 -m src %*
) else (
    python -m src %*
)
exit /b %errorlevel%
