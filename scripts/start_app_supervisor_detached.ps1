# 以 WMI 方式启动 App 守护，脱离当前命令行 Job。
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = (Get-Command python).Source
$existing = Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match 'python' -and $_.CommandLine -like '*app_service_supervisor.py*'
}
if ($existing) {
    Write-Output ("supervisor already running: " + (($existing | ForEach-Object { $_.ProcessId }) -join ','))
    exit 0
}
$cmd = '"' + $py + '" "' + (Join-Path $root 'scripts\app_service_supervisor.py') + '" --interval 10'
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
    CommandLine = $cmd
    CurrentDirectory = $root
}
if ($r.ReturnValue -ne 0) { throw ("Win32_Process.Create failed: " + $r.ReturnValue) }
Write-Output ("supervisor started detached: " + $r.ProcessId)
