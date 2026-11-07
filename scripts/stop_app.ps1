param(
  [int]$Port = 8765,
  [switch]$DryRun,
  [switch]$NoTsa,
  [switch]$NoApp
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$TsaPidFile = Join-Path $Root "dgtf_memory\tsa_lan.pid"
$StartApp = Join-Path $Root "scripts\start_app.ps1"

function Get-Cmd($id) {
  try { (Get-CimInstance Win32_Process -Filter ("ProcessId=" + [int]$id)).CommandLine } catch { "" }
}

if (-not $NoTsa -and (Test-Path -LiteralPath $TsaPidFile)) {
  $tid = 0
  try { $tid = [int](Get-Content -LiteralPath $TsaPidFile -Raw).Trim() } catch { $tid = 0 }
  if ($tid -gt 0) {
    $cmd = Get-Cmd $tid
    if ($cmd -and ($cmd -match "tsa_lan_server\.py")) {
      if ($DryRun) { Write-Host ("would stop TSA pid=" + $tid) }
      else {
        Stop-Process -Id $tid -Force -ErrorAction SilentlyContinue
        Write-Host ("TSA stopped: pid=" + $tid)
      }
    } else {
      Write-Host ("TSA pid file stale; not matched: pid=" + $tid)
    }
  }
  if (-not $DryRun) { Remove-Item -LiteralPath $TsaPidFile -Force -ErrorAction SilentlyContinue }
}

if (-not $NoTsa) {
  $procs = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
             Where-Object { $_.CommandLine -match "tsa_lan_server\.py" })
  foreach ($p in $procs) {
    if ($DryRun) { Write-Host ("would stop TSA process pid=" + $p.ProcessId) }
    else {
      Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
      Write-Host ("TSA process stopped: pid=" + $p.ProcessId)
    }
  }
  if (-not $DryRun) { Remove-Item -LiteralPath $TsaPidFile -Force -ErrorAction SilentlyContinue }
}

if (-not $NoApp) {
  if ($DryRun) {
    Write-Host ("would run: " + $StartApp + " -Stop -Port " + $Port)
  } else {
    & powershell -NoProfile -ExecutionPolicy Bypass -File $StartApp -Stop -Port $Port
  }
}
