@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
call "%~dp0ty-tts.cmd" doctor
set "ret=%errorlevel%"
if /i not "%~1"=="--quiet" pause
exit /b %ret%
