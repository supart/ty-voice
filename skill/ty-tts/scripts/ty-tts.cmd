@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
set /p TY_ROOT=<"%~dp0..\location.txt"
if not exist "%TY_ROOT%\ty-tts.cmd" (
 echo TY Voice moved. Run installer again. 1>&2
 exit /b 2
)
"%TY_ROOT%\ty-tts.cmd" %*
