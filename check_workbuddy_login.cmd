@echo off
setlocal EnableExtensions
title WorkBuddy CLI - check login state

rem Read-only check: runs one minimal CLI call and reports whether
rem WorkBuddy CLI is actually authenticated. No files are changed.

set "CLI_JS=%DGTF_CODEBUDDY_EXE%"
if not defined CLI_JS set "CLI_JS=E:\workbuddy\resources\app.asar.unpacked\cli\bin\codebuddy"
rem WorkBuddy updates may leave bin/codebuddy without its dist/ target.
rem The lite bundle in dist/ is the working entry in that case.
set "CLI_DIST=E:\workbuddy\resources\app.asar.unpacked\cli\dist"
if not defined DGTF_CODEBUDDY_EXE (
  if not exist "%CLI_DIST%\codebuddy" if not exist "%CLI_DIST%\codebuddy.js" (
    if exist "%CLI_DIST%\codebuddy-lite-wb.mjs" set "CLI_JS=%CLI_DIST%\codebuddy-lite-wb.mjs"
  )
)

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
