@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo [dev] Python not found. Install Python 3.13+ and retry.
  exit /b 1
)
python scripts\dev.py %*
exit /b %errorlevel%
