param(
  [string]$Adapter = "以太网",
  [switch]$DryRun
)
$ErrorActionPreference = "Stop"
$id = [Security.Principal.WindowsIdentity]::GetCurrent()
$p = New-Object Security.Principal.WindowsPrincipal($id)
if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
  Write-Error "需要管理员权限才能禁用/启用网卡；请以管理员 PowerShell 运行。"
  exit 1
}
$ad = Get-NetAdapter -Name $Adapter -ErrorAction Stop
if ($DryRun) {
  Write-Host ("would disable adapter: " + $ad.Name + " (" + $ad.InterfaceDescription + ")")
  Write-Host "then sign in App; verify it falls back to LAN TSA"
  Write-Host "finally restore adapter"
  exit 0
}
try {
  Write-Host ("disabling adapter: " + $ad.Name)
  Disable-NetAdapter -Name $Adapter -Confirm:$false
  Start-Sleep -Seconds 3
  Write-Host "network disabled; run offline signing test now"
  Write-Host "restore in 60 seconds..."
  Start-Sleep -Seconds 60
} finally {
  Write-Host ("enabling adapter: " + $ad.Name)
  Enable-NetAdapter -Name $Adapter -Confirm:$false
}
