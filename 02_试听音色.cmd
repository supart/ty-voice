@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
call "%~dp0ty-tts.cmd" preview --out "%~dp0试听\同稿三声"
set "ret=%errorlevel%"
if "%ret%"=="0" if /i not "%~1"=="--quiet" start "" "%~dp0试听\同稿三声"
if /i not "%~1"=="--quiet" pause
exit /b %ret%
