@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
if not exist "%~dp0..\..\runtime\python.exe" (
 echo 未找到原版运行环境。请把 Thai-Extension 文件夹放在 TY-Voice 目录内。 1>&2
 exit /b 2
)
"%~dp0..\..\runtime\python.exe" -I -B -X utf8 "%~dp0install-thai.py" %*
exit /b %errorlevel%
