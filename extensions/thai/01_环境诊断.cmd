@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
call "%~dp0ty-tts.cmd" doctor --require-thai
set "ret=%errorlevel%"
if /i not "%~1"=="--quiet" pause
exit /b %ret%
