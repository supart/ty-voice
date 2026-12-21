@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
call "%~dp0ty-tts.cmd" render --input "%~dp0examples\thai.json" --out "%~dp0试听"
set "ret=%errorlevel%"
if "%ret%"=="0" if /i not "%~1"=="--quiet" start "" "%~dp0试听\完整人声.wav"
if /i not "%~1"=="--quiet" pause
exit /b %ret%
