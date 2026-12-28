@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul

set "ASR_CMD=%TY_ASR_ROOT%\asr-win.cmd"
if not exist "%ASR_CMD%" (
  echo {"ok":false,"error":"请设置 TY_ASR_ROOT，指向包含 asr-win.cmd 的 Windows ASR 补丁目录"}
  exit /b 2
)
call "%ASR_CMD%" %*
exit /b %errorlevel%
