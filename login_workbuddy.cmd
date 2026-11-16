@echo off
setlocal EnableExtensions
title WorkBuddy CLI - login

rem One-click entry for WorkBuddy CLI TUI.
rem After the TUI opens, type:  /login   then press ENTER.
rem All text below is ASCII on purpose (cmd.exe encoding).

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

echo ============================================================
echo  WorkBuddy CLI login
echo ============================================================
echo.
echo  IMPORTANT: a window will open. In that window type:
echo.
echo      /login
echo.
echo  then press ENTER, follow the browser/account authorization,
echo  and finally type /exit to leave.
echo.
echo  If the window closes immediately, do NOT assume login worked.
echo  Come back and run:  check_workbuddy_login.cmd
echo.
echo Node : %NODE_EXE%
echo CLI  : %CLI_JS%
echo.

"%NODE_EXE%" "%CLI_JS%"

echo.
echo ------------------------------------------------------------
echo  CLI window closed. Verifying login state now ...
echo ------------------------------------------------------------
"%NODE_EXE%" "%CLI_JS%" -p --output-format json --model fast-model "reply OK"
echo.
echo If you see "Authentication required" above, login did NOT complete.
echo Run this file again and type /login in the window that opens.
echo.
pause
exit /b 0
