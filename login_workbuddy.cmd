@echo off
setlocal EnableExtensions
title WorkBuddy CLI - login

rem One-click entry for WorkBuddy CLI TUI.
rem After the TUI opens, type:  /login
rem All text below is ASCII on purpose (cmd.exe encoding).

set "CLI_JS=%DGTF_CODEBUDDY_EXE%"
if not defined CLI_JS set "CLI_JS=E:\workbuddy\resources\app.asar.unpacked\cli\bin\codebuddy"

set "NODE_EXE=%DGTF_NODE_EXE%"
if not defined NODE_EXE (
  for /d %%D in ("%USERPROFILE%\.workbuddy\binaries\node\versions\*") do (
    if exist "%%D\node.exe" set "NODE_EXE=%%D\node.exe"
  )
)

if not exist "%CLI_JS%" (
  echo [ERROR] codebuddy not found: %CLI_JS%
  echo Set DGTF_CODEBUDDY_EXE to the correct path and retry.
  pause
  exit /b 1
)
if not defined NODE_EXE (
  echo [ERROR] node.exe not found under %USERPROFILE%\.workbuddy\binaries\node\versions
  echo Set DGTF_NODE_EXE to the correct path and retry.
  pause
  exit /b 1
)

echo Starting WorkBuddy CLI TUI ...
echo.
echo   In the TUI, type:   /login
echo   Finish the browser/account authorization, then type:  /exit
echo.
echo Node : %NODE_EXE%
echo CLI  : %CLI_JS%
echo.

"%NODE_EXE%" "%CLI_JS%"

echo.
echo CLI exited. You can close this window.
pause
exit /b 0
