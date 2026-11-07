param(
  [switch]$Remove,
  [switch]$DryRun,
  [string]$Time = "09:00"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$TaskName = "DGTF-BrowserE2E"
$Runner = Join-Path $Root "scripts\run_scheduled_e2e.ps1"
if ($Remove) {
  if ($DryRun) { Write-Host ("would delete task " + $TaskName); exit 0 }
  schtasks /Delete /TN $TaskName /F | Out-Host
  exit $LASTEXITCODE
}
$tr = 'powershell -NoProfile -ExecutionPolicy Bypass -File "' + $Runner + '"'
if ($DryRun) {
  Write-Host ("would create daily task " + $TaskName + " at " + $Time)
  Write-Host ("TR: " + $tr)
  exit 0
}
schtasks /Create /TN $TaskName /SC DAILY /ST $Time /TR $tr /F | Out-Host
Write-Host ("task " + $TaskName + " installed")
exit $LASTEXITCODE
