@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
call "%~dp0tools\install-skill.cmd" install
set "ret=%errorlevel%"
if /i not "%~1"=="--quiet" pause
exit /b %ret%
