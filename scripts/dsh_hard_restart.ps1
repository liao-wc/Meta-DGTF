# DGTF_DSH_HardRestart - guarded headless DSH host recovery (2026-12-16)
# Slow RPC != hang (session/list can take 3-10s). Act only on confirmed liveness failure.
# Evidence: process Responding, port, HTTP GET / x3, App /api/dsh/health?deep=1, recovery state.
# Act only if host exists, App deep health is not ok/unavailable, AND (root HTTP fails 3/3
# or window unresponsive 2 checks). 30-min cooldown. Not running => skip.
# ASCII only (PowerShell 5.1 reads BOM-less scripts as ANSI).
$ErrorActionPreference = 'SilentlyContinue'
$root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $root 'logs\dsh_hard_restart.log'
$outPath = Join-Path $root 'docs\reports\dsh_hard_restart_latest.json'
$statePath = Join-Path $root 'dgtf_memory\dsh_hard_restart_last.json'
$urlPath = Join-Path $root 'dgtf_memory\dsh_web_url.txt'
$tokenPath = Join-Path $root 'dgtf_memory\.access_token'
$exe = 'C:\Users\18432\AppData\Local\Programs\DeepSeek Harness\DeepSeek Harness.exe'
if ($env:DGTF_DSH_HARD_RESTART_EXE) { $exe = $env:DGTF_DSH_HARD_RESTART_EXE }
$cooldown = 1800
if ($env:DGTF_DSH_HARD_RESTART_COOLDOWN_S) {
  $c = 0
  if ([int]::TryParse($env:DGTF_DSH_HARD_RESTART_COOLDOWN_S, [ref]$c) -and $c -gt 0) { $cooldown = $c }
}

New-Item -ItemType Directory -Force -Path (Join-Path $root 'logs') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $root 'docs\reports') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $root 'dgtf_memory') | Out-Null

function Log([string]$m) {
  try { Add-Content -LiteralPath $log -Value ((Get-Date -Format o) + ' ' + $m) -Encoding UTF8 } catch {}
}

function Get-DshPort {
  $p = 63675
  try {
    if (Test-Path -LiteralPath $urlPath) {
      $u = (Get-Content -LiteralPath $urlPath -Raw).Trim()
      $m = [regex]::Match($u, ':(\d{2,5})/?$')
      if ($m.Success) { $p = [int]$m.Groups[1].Value }
    }
  } catch {}
  return $p
}

function Test-Port([int]$p) {
  $c = $null
  try {
    $c = New-Object System.Net.Sockets.TcpClient
    $ar = $c.BeginConnect('127.0.0.1', $p, $null, $null)
    $ok = $ar.AsyncWaitHandle.WaitOne(1000)
    if ($ok) { $c.EndConnect($ar) }
    $c.Close()
    return [bool]$ok
  } catch {
    if ($c) { try { $c.Close() } catch {} }
    return $false
  }
}

function Get-Procs {
  $ps = @(Get-Process -Name 'DeepSeek Harness' -ErrorAction SilentlyContinue)
  $pids = @(); $bad = 0; $win = 0
  foreach ($p in $ps) {
    $pids += [int]$p.Id
    try {
      if ($p.MainWindowHandle -ne 0) { $win++ }
      if ($p.Responding -eq $false) { $bad++ }
    } catch {}
  }
  return @{ count = $ps.Count; pids = $pids; bad = $bad; windows = $win }
}

function Test-Root([int]$p, [int]$tries, [int]$timeout) {
  $ok = 0; $err = ''
  for ($i = 0; $i -lt $tries; $i++) {
    try {
      $req = [System.Net.HttpWebRequest]::Create("http://127.0.0.1:$p/")
      $req.Method = 'GET'
      $req.Timeout = $timeout * 1000
      $req.ReadWriteTimeout = $timeout * 1000
      $req.Proxy = $null
      $req.KeepAlive = $false
      $resp = $req.GetResponse()
      $code = [int]$resp.StatusCode
      $resp.Close()
      if ($code -ge 100 -and $code -lt 500) { $ok++ } else { $err = "http_$code" }
    } catch {
      $ex = $_.Exception
      $hcode = 0
      while ($ex -ne $null) {
        try {
          if ($ex.Response -ne $null) {
            $hcode = [int]$ex.Response.StatusCode
            try { $ex.Response.Close() } catch {}
            break
          }
        } catch {}
        $ex = $ex.InnerException
      }
      # Any HTTP response (even 401/404) means the host is alive.
      if ($hcode -ge 100 -and $hcode -lt 500) { $ok++; $err = "http_$hcode" }
      else { $err = $_.Exception.Message }
    }
    if ($i -lt ($tries - 1)) { Start-Sleep -Seconds 2 }
  }
  return @{ ok = ($ok -gt 0); ok_count = $ok; tries = $tries; last_error = $err }
}

function Get-AppHealth {
  $r = @{ attempted = $false; http_ok = $false; ok = $null; state = ''; port_ok = $null; rpc_ok = $null; rpc_ms = $null; age_s = $null; consecutive_fail = $null; circuit_open = $null; last_error = ''; error = '' }
  try {
    if (-not (Test-Path -LiteralPath $tokenPath)) { $r.error = 'no_token'; return $r }
    $tok = (Get-Content -LiteralPath $tokenPath -Raw).Trim()
    if (-not $tok) { $r.error = 'empty_token'; return $r }
    $r.attempted = $true
    $url = 'https://127.0.0.1:8765/api/dsh/health?deep=1&t=' + [uri]::EscapeDataString($tok)
    $req = [System.Net.HttpWebRequest]::Create($url)
    $req.Method = 'GET'
    $req.Timeout = 25000
    $req.ReadWriteTimeout = 25000
    $req.Proxy = $null
    $req.KeepAlive = $false
    $req.Headers.Add('X-DGTF-Token', $tok)
    $resp = $req.GetResponse()
    $sr = New-Object System.IO.StreamReader($resp.GetResponseStream(), [System.Text.Encoding]::UTF8)
    $txt = $sr.ReadToEnd()
    $sr.Close(); $resp.Close()
    $d = $txt | ConvertFrom-Json
    $r.http_ok = $true
    if ($d.ok -ne $null) { $r.ok = [bool]$d.ok }
    if ($d.state -ne $null) { $r.state = [string]$d.state }
    if ($d.port_ok -ne $null) { $r.port_ok = [bool]$d.port_ok }
    if ($d.rpc -ne $null) {
      if ($d.rpc.ok -ne $null) { $r.rpc_ok = [bool]$d.rpc.ok }
      if ($d.rpc.ms -ne $null) { $r.rpc_ms = [int]$d.rpc.ms }
    }
    if ($d.age_s -ne $null) { $r.age_s = [double]$d.age_s }
    if ($d.consecutive_fail -ne $null) { $r.consecutive_fail = [int]$d.consecutive_fail }
    if ($d.circuit -ne $null -and $d.circuit.open -ne $null) { $r.circuit_open = [bool]$d.circuit.open }
    if ($d.last_error -ne $null) { $r.last_error = [string]$d.last_error.msg }
  } catch { $r.error = $_.Exception.Message }
  return $r
}

function Save-Json([string]$path, $obj) {
  try {
    $json = $obj | ConvertTo-Json -Depth 5
    [System.IO.File]::WriteAllText($path, $json + "`r`n", (New-Object System.Text.UTF8Encoding($false)))
  } catch {}
}

$now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$port = Get-DshPort
$p1 = Get-Procs
$unresponsive = $false
if ($p1.count -gt 0 -and $p1.bad -gt 0) {
  Start-Sleep -Seconds 2
  $p2 = Get-Procs
  if ($p2.bad -gt 0) { $unresponsive = $true; $p1 = $p2 }
}
$portOpen = Test-Port $port
$rootProbe = Test-Root $port 3 5
$appH = Get-AppHealth
$state = $null
if (Test-Path -LiteralPath $statePath) {
  try { $state = (Get-Content -LiteralPath $statePath -Raw) | ConvertFrom-Json } catch {}
}
$lastAct = 0.0
if ($state -ne $null -and $state.last_action_ts -ne $null) { $lastAct = [double]$state.last_action_ts }
$appFresh = ($appH.attempted -and $appH.http_ok -and ($appH.age_s -eq $null -or [double]$appH.age_s -le 180))
$appOk = ($appFresh -and $appH.ok -eq $true)

$verdict = 'healthy'
$reasons = @()
if ($p1.count -eq 0 -and -not $portOpen) {
  $verdict = 'not_running'
} elseif ($appOk) {
  if ($unresponsive) { $verdict = 'healthy_ui_unresponsive_but_rpc_ok' }
} elseif (-not $rootProbe.ok -or $unresponsive) {
  $verdict = 'confirmed_hung'
  if (-not $rootProbe.ok) { $reasons += ('root_http_fail=' + $rootProbe.ok_count + '/' + $rootProbe.tries + ':' + $rootProbe.last_error) }
  if ($unresponsive) { $reasons += 'process_unresponsive_2x' }
  if ($appH.http_ok -and $appH.ok -eq $false) {
    $reasons += ('app_state=' + $appH.state + ',consecutive_fail=' + $appH.consecutive_fail + ',circuit_open=' + $appH.circuit_open)
  } elseif (-not $appH.http_ok) {
    $reasons += ('app_probe_unavailable:' + $appH.error)
  } elseif (-not $appFresh) {
    $reasons += 'app_probe_stale'
  }
} else {
  $verdict = 'busy_no_hard_failure'
}

$out = @{
  schema = 'dgtf.dsh_hard_restart.v1'
  ts = (Get-Date -Format o)
  verdict = $verdict
  action_taken = $false
  ok = $true
  port = $port
  procs = $p1
  port_open = $portOpen
  root_http = $rootProbe
  app_health = $appH
  app_fresh = $appFresh
  reasons = $reasons
  cooldown_s = $cooldown
}

if ($verdict -ne 'confirmed_hung') {
  Log ('skip verdict=' + $verdict + ' port=' + $port + ' port_open=' + $portOpen + ' procs=' + $p1.count + ' app_ok=' + $appH.ok + ' app_state=' + $appH.state + ' reasons=' + ($reasons -join ','))
  Save-Json $outPath $out
  exit 0
}

if ($lastAct -gt 0 -and ($now - $lastAct) -lt $cooldown) {
  $out.verdict = 'hung_cooldown'
  $out.reasons = $reasons + ('cooldown_remaining_s=' + [math]::Round($cooldown - ($now - $lastAct), 1))
  Log ('skip verdict=hung_cooldown port=' + $port + ' since_last_action_s=' + [math]::Round($now - $lastAct, 1))
  Save-Json $outPath $out
  exit 0
}

$out.action_taken = $true
Log ('ACTION hard-restart begin port=' + $port + ' pids=' + ($p1.pids -join ',') + ' reasons=' + ($reasons -join ','))
try {
  foreach ($p in @(Get-Process -Name 'DeepSeek Harness' -ErrorAction SilentlyContinue)) {
    try { Stop-Process -Id $p.Id -Force } catch {}
  }
  Start-Sleep -Seconds 6
  for ($k = 0; $k -lt 3; $k++) {
    $left = @(Get-Process -Name 'DeepSeek Harness' -ErrorAction SilentlyContinue)
    if ($left.Count -eq 0) { break }
    foreach ($p in $left) { try { Stop-Process -Id $p.Id -Force } catch {} }
    Start-Sleep -Seconds 2
  }
  $out.after_kill = Get-Procs
  if (-not (Test-Path -LiteralPath $exe)) { throw ('dsh exe missing: ' + $exe) }
  Start-Process -FilePath $exe -WorkingDirectory (Split-Path -Parent $exe)
  $recovered = $false
  $waited = 0
  for ($w = 0; $w -lt 20; $w++) {
    Start-Sleep -Seconds 3
    $waited += 3
    if ((Get-Procs).count -gt 0) {
      if ((Test-Root $port 1 3).ok) { $recovered = $true; break }
    }
  }
  $out.after = @{ procs = (Get-Procs); port_open = (Test-Port $port); root_http = (Test-Root $port 1 3); waited_s = $waited }
  $out.ok = $recovered
  $out.result = if ($recovered) { 'restarted_and_recovered' } else { 'restart_failed_or_not_ready' }
  Save-Json $statePath @{ last_action_ts = $now; last_result = $out.result; last_verdict = $verdict; last_reasons = $reasons }
  Log ('ACTION hard-restart end result=' + $out.result + ' waited_s=' + $waited + ' procs=' + $out.after.procs.count + ' port_open=' + $out.after.port_open)
  Save-Json $outPath $out
  if ($recovered) { exit 0 } else { exit 1 }
} catch {
  $out.ok = $false
  $out.result = 'action_error'
  $out.error = $_.Exception.Message
  Save-Json $statePath @{ last_action_ts = $now; last_result = $out.result; last_verdict = $verdict; last_reasons = $reasons; last_error = $out.error }
  Log ('ACTION hard-restart error: ' + $out.error)
  Save-Json $outPath $out
  exit 1
}
