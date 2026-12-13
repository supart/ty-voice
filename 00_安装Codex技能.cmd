@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
"%~dp0runtime\python.exe" -I -B -X utf8 "%~dp0engine\install.py" install
set "ret=%errorlevel%"
if /i not "%~1"=="--quiet" pause
exit /b %ret%
