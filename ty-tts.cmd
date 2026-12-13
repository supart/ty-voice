@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PATH=%~dp0runtime;%~dp0runtime\Library\bin;%~dp0runtime\DLLs;%~dp0tools\ffmpeg;%SystemRoot%\System32;%SystemRoot%"
set "PYTHONHOME="
set "PYTHONPATH="
set "CONDA_PREFIX="
set "CUDA_PATH="
"%~dp0runtime\python.exe" -I -B -X utf8 "%~dp0engine\main.py" %*
exit /b %errorlevel%
