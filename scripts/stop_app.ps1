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

# ---------- 1) 先停后台守护：不停它们，服务被杀了也会被重新拉起 ----------
$guardPatterns = 'app_service_supervisor\.py|autonomy_daemon\.py|agent_daemon\.py|hybrid_chain_watchdog\.py'
$guards = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
            Where-Object { $_.CommandLine -and $_.CommandLine -match $guardPatterns })
foreach ($p in $guards) {
  if ($DryRun) { Write-Host ("would stop guard: pid=" + $p.ProcessId) }
  else {
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    Write-Host ("guard stopped: pid=" + $p.ProcessId)
  }
}

# ---------- 2) 再停本地模型服务（只动本项目路径下的进程，避免误杀别的项目）----------
$svcPatterns = 'forge\.proxy|lodedb_service\.py|rag_embed_service\.py'
$svcs = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
          Where-Object { $_.CommandLine -and $_.CommandLine -match 'Meta-DGTF' -and $_.CommandLine -match $svcPatterns })
foreach ($p in $svcs) {
  if ($DryRun) { Write-Host ("would stop service: pid=" + $p.ProcessId) }
  else {
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    Write-Host ("service stopped: pid=" + $p.ProcessId)
  }
}

# llama-server 是独立 exe，按路径归属判断
$llamas = @(Get-CimInstance Win32_Process -Filter "Name='llama-server.exe'" |
            Where-Object { $_.CommandLine -and $_.CommandLine -match 'Meta-DGTF' })
foreach ($p in $llamas) {
  if ($DryRun) { Write-Host ("would stop llama-server: pid=" + $p.ProcessId) }
  else {
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    Write-Host ("llama-server stopped: pid=" + $p.ProcessId)
  }
}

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
