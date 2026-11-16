@echo off
setlocal EnableExtensions
title WorkBuddy CLI - check login state

rem Read-only check: runs one minimal CLI call and reports whether
rem WorkBuddy CLI is actually authenticated. No files are changed.

set "CLI_JS=%DGTF_CODEBUDDY_EXE%"
if not defined CLI_JS set "CLI_JS=E:\workbuddy\resources\app.asar.unpacked\cli\bin\codebuddy"

set "NODE_EXE=%DGTF_NODE_EXE%"
if not defined NODE_EXE (
  for /d %%D in ("%USERPROFILE%\.workbuddy\binaries\node\versions\*") do (
    if exist "%%D\node.exe" set "NODE_EXE=%%D\node.exe"
  )
)

echo Checking WorkBuddy CLI login state ...
echo.
"%NODE_EXE%" "%CLI_JS%" -p --output-format json --model fast-model "reply OK"
echo.
echo ------------------------------------------------------------
echo  If output contains "Authentication required"  = NOT logged in.
echo  If output contains a normal answer            = logged in.
echo  Not logged in? Run login_workbuddy.cmd and type /login.
echo ------------------------------------------------------------
pause
exit /b 0
