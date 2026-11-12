param([int]$Delay = 20)
$ErrorActionPreference = 'Continue'
$root = 'C:\dgtf_app'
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
Start-Sleep -Seconds 20
$proc = Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'DeepSeek Harness.exe' } | Select-Object -First 1
Log ("restart finished dsh_pid=" + ($(if ($proc) { $proc.ProcessId } else { 'missing' })))
$mcp = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*dgtf_mcp_server.py*' } | Select-Object -First 1
if ($mcp) { Log ("mcp_server_pid=" + $mcp.ProcessId) } else { Log "mcp_server_pid=missing" }
