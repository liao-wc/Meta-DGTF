param([int]$Delay = 20)
$ErrorActionPreference = 'Continue'
$root = 'D:\Meta-DGTF-道生三阶模型'
$log = Join-Path $root 'docs\dsh_restart_latest.log'
$exe = 'C:\Users\18432\AppData\Local\Programs\DeepSeek Harness\DeepSeek Harness.exe'
function Log($m) { Add-Content -Path $log -Value ("[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m) -Encoding UTF8 }
Log "restart requested delay=$Delay s"
Start-Sleep -Seconds $Delay
try {
    Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'DeepSeek Harness.exe' } | ForEach-Object {
        Log ("stopping pid=" + $_.ProcessId)
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }
} catch { Log ("stop error: " + $_.Exception.Message) }
Start-Sleep -Seconds 5
try {
    Start-Process -FilePath $exe
    Log "started DeepSeek Harness"
} catch { Log ("start error: " + $_.Exception.Message) }
$ok = $false
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 2
    try {
        $r = Invoke-WebRequest -Uri 'http://127.0.0.1:60064/' -UseBasicParsing -TimeoutSec 4
        if ($r.StatusCode -ge 200) { $ok = $true; break }
    } catch {
        if ($_.Exception.Response -and $_.Exception.Response.StatusCode.value__ -eq 401) { $ok = $true; break }
    }
}
Log ("restart finished web_ready=" + $ok)
if ($ok) { Log "mcp config expected next: mcp__dgtf__dgtf_verify" }
