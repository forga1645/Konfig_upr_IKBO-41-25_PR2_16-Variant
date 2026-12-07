@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set PYTHONPATH=%CD%\src

set DEFAULT_ARGS=--config config.test.toml --reverse-dependencies
if not "%~1"=="" set DEFAULT_ARGS=

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 -u -m dependency_visualizer %DEFAULT_ARGS% %*
    goto :finish
)

where python >nul 2>nul
if %errorlevel%==0 (
    python -u -m dependency_visualizer %DEFAULT_ARGS% %*
    goto :finish
)

echo Python 3.11+ not found. Please install Python and add it to PATH.
pause
exit /b 1

:finish
if %errorlevel% neq 0 (
    echo.
    echo Application finished with an error.
)
pause
endlocal