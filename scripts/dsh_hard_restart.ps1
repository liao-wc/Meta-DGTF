$ErrorActionPreference = 'SilentlyContinue'
Start-Sleep -Seconds 60
$root = 'D:\Meta-DGTF-道生三阶模型'
$log = Join-Path $root 'docs\reports\dsh_hard_restart_20261130.log'
"$(Get-Date -Format o) hard restart begin" | Out-File -FilePath $log -Encoding utf8 -Append
Get-Process -Name 'DeepSeek Harness' | Stop-Process -Force
Start-Sleep -Seconds 6
$exe = 'C:\Users\18432\AppData\Local\Programs\DeepSeek Harness\DeepSeek Harness.exe'
if (Test-Path $exe) {
  Start-Process -FilePath $exe -WorkingDirectory (Split-Path $exe)
  "$(Get-Date -Format o) restarted $exe" | Out-File -FilePath $log -Encoding utf8 -Append
} else {
  "$(Get-Date -Format o) exe missing $exe" | Out-File -FilePath $log -Encoding utf8 -Append
}
