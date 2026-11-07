# daily browser E2E: ensure App, run gate, log
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$Log = Join-Path $Root "logs\browser_e2e_scheduled.log"
New-Item -ItemType Directory -Force (Split-Path -Parent $Log) | Out-Null
function Log($m) { Add-Content -LiteralPath $Log -Value ((Get-Date).ToString("s") + " " + $m) -Encoding UTF8 }
try {
  $t = (Get-Content (Join-Path $Root "dgtf_memory\.access_token") -Raw -ErrorAction Stop).Trim()
  $ok = $false
  try {
    $r = Invoke-WebRequest -Uri ("https://127.0.0.1:8765/api/health?t=" + $t) -SkipCertificateCheck -TimeoutSec 5 -UseBasicParsing
    $ok = ($r.StatusCode -eq 200)
  } catch { $ok = $false }
  if (-not $ok) {
    Log "app down; starting shortcut"
    Start-Process (Join-Path $env:USERPROFILE "Desktop\Meta-DGTF-个人工作台.lnk")
    for ($i=0; $i -lt 240; $i++) {
      Start-Sleep -Milliseconds 500
      try {
        $r = Invoke-WebRequest -Uri ("https://127.0.0.1:8765/api/health?t=" + $t) -SkipCertificateCheck -TimeoutSec 3 -UseBasicParsing
        if ($r.StatusCode -eq 200) { $ok = $true; break }
      } catch {}
    }
  }
  Log ("health=" + $ok)
  $out = & python (Join-Path $Root "scripts\gate_browser_e2e.py") 2>&1
  $code = $LASTEXITCODE
  Log ("gate rc=" + $code)
  $out | ForEach-Object { Log ("  " + $_) }
  exit $code
} catch {
  Log ("fatal: " + $_.Exception.Message)
  exit 1
}
