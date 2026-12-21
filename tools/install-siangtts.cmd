@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
if exist "%~dp0..\..\runtime\python.exe" if not exist "%~dp0..\runtime\python.exe" set "TY_VOICE_BASE=%~dp0..\.."
if not defined TY_VOICE_BASE set "TY_VOICE_BASE=%~dp0..\."
if not exist "%TY_VOICE_BASE%\runtime\python.exe" (
 echo 未找到原版运行环境。请把 Thai-Extension 文件夹放在 TY-Voice 目录内。 1>&2
 exit /b 2
)
"%TY_VOICE_BASE%\runtime\python.exe" -I -B -X utf8 "%~dp0install-siangtts.py" %*
exit /b %errorlevel%
