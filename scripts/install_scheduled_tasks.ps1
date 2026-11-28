# 注册/刷新本项目依赖的 Windows 计划任务（可重复执行，/f 覆盖同名任务）。
#
# 2026-11-28 运维背景：
#   · DGTF-BrowserE2E 原来每天 09:00 跑，但脚本无 UTF-8 BOM + 用了 PS6 才有的
#     -SkipCertificateCheck，连续多天 Last Result=1 —— 已修脚本；这里固化任务定义。
#   · DGTF_CleanC_Temp 原本是「一次性」任务（只在 11-25 03:00 跑过一次），
#     之后再没清理过；C 盘 Temp 累积了 2 万多个本项目测试临时目录。改为每天 03:00。
#
# 用法（普通用户权限即可，任务以当前登录用户交互运行）：
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install_scheduled_tasks.ps1
#   powershell ... -File scripts\install_scheduled_tasks.ps1 -RunNow   # 建好后立刻各跑一次
param(
  [switch]$RunNow
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { throw "找不到 python，无法注册 CleanC_Temp 任务" }

function New-DailyTask([string]$name, [string]$tr, [string]$time) {
  & schtasks.exe /create /tn $name /tr $tr /sc DAILY /st $time /f | Out-Null
  if ($LASTEXITCODE -ne 0) { throw ("schtasks create 失败: " + $name + " rc=" + $LASTEXITCODE) }
  # 计划任务「仅在空闲时运行」等默认项保持系统默认；电池模式策略沿用原任务。
  $v = schtasks.exe /query /tn $name /fo LIST /v 2>&1
  $next = ($v | Select-String -Pattern "^Next Run Time:" | Select-Object -First 1).Line
  $cmd = ($v | Select-String -Pattern "^Task To Run:" | Select-Object -First 1).Line
  Write-Host ("[ok] " + $name + "  " + $next)
  Write-Host ("     " + $cmd)
}

$e2eScript = Join-Path $Root "scripts\run_scheduled_e2e.ps1"
$cleanScript = Join-Path $Root "scripts\cleanup_c_temp.py"

# 1) 每日 09:00：确保 App 在线 + 浏览器 E2E 证据
New-DailyTask "DGTF-BrowserE2E" `
  ('powershell -NoProfile -ExecutionPolicy Bypass -File "' + $e2eScript + '"') "09:00"

# 2) 每日 03:00：清 C 盘 Temp 里本项目 2 天前的测试临时目录
New-DailyTask "DGTF_CleanC_Temp" `
  ('"' + $py + '" "' + $cleanScript + '" --days 2') "03:00"

if ($RunNow) {
  foreach ($n in @("DGTF-BrowserE2E", "DGTF_CleanC_Temp")) {
    & schtasks.exe /run /tn $n | Out-Null
    Write-Host ("[run] " + $n)
  }
}
