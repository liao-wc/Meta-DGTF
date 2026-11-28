# 注册/刷新本项目依赖的 Windows 计划任务与登录启动项（可重复执行，/f 覆盖同名任务）。
#
# ★ 2026-11-28 无头约束：所有被自动拉起的外部命令一律经 wscript 隐藏窗口执行，
#   不闪控制台。计划任务动作为：
#       wscript.exe "scripts\hidden\run_xxx.vbs"
#   VBS 里用 WScript.Shell.Run(cmd, 0, wait) —— 0 = 隐藏窗口；
#   需要结果的任务 wait=True 并把子进程退出码作为任务 Last Result。
#
# 2026-11-28 运维背景：
#   · DGTF-BrowserE2E 原来每天 09:00 跑，但脚本无 UTF-8 BOM + 用了 PS6 才有的
#     -SkipCertificateCheck，连续多天 Last Result=1 —— 已修脚本；这里固化任务定义。
#   · DGTF_CleanC_Temp 原本是「一次性」任务（只在 11-25 03:00 跑过一次），
#     之后 C 盘 Temp 累积 2 万多个本项目测试临时目录。改为每天 03:00。
#   · DGTF-CleanOrphans：释出流程重启 App 会留下 msedgedriver + headless Edge 孤儿，
#     每 30 分钟清一次（只认「父进程已死」，不碰用户自己的 Edge）。
#   · 登录启动项用 VBS（不是 .cmd）—— .cmd 会在登录时闪一个黑窗。
param(
  [switch]$RunNow
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { throw "找不到 python，无法注册 CleanC_Temp 任务" }

$wscript = Join-Path $env:WINDIR "System32\wscript.exe"
$hiddenDir = Join-Path $Root "scripts\hidden"
New-Item -ItemType Directory -Force -Path $hiddenDir | Out-Null
$ansi = [Text.Encoding]::GetEncoding(
  [Globalization.CultureInfo]::CurrentCulture.TextInfo.ANSICodePage)

function Write-HiddenVbs([string]$name, [string]$cmdLine, [bool]$wait) {
  # 用 & Chr(34) & 包住路径，避免在 VBS 字面量里转义双引号；文件按 ANSI 写，
  # wscript 按系统代码页读，中文路径正常。
  $cmdLit = '"' + ($cmdLine -replace '"', '" & Chr(34) & "') + '"'
  $sb = New-Object System.Text.StringBuilder
  [void]$sb.Append("' 由 scripts\install_scheduled_tasks.ps1 生成，请勿手改`r`n")
  [void]$sb.Append("Set sh = CreateObject(`"WScript.Shell`")`r`n")
  [void]$sb.Append("c = " + $cmdLit + "`r`n")
  if ($wait) {
    [void]$sb.Append("rc = sh.Run(c, 0, True)`r`n")
    [void]$sb.Append("WScript.Quit rc`r`n")
  } else {
    [void]$sb.Append("sh.Run c, 0, False`r`n")
  }
  $path = Join-Path $hiddenDir $name
  [IO.File]::WriteAllText($path, $sb.ToString(), $ansi)
  return $path
}

function Invoke-Schtasks([string[]]$argv) {
  & schtasks.exe @argv | Out-Null
  if ($LASTEXITCODE -ne 0) { throw ("schtasks " + ($argv -join ' ') + " rc=" + $LASTEXITCODE) }
}

function Show-Task([string]$name, [string]$label) {
  $v = schtasks.exe /query /tn $name /fo LIST /v 2>&1
  $next = ($v | Select-String -Pattern "^Next Run Time:" | Select-Object -First 1).Line
  Write-Host ("[ok] " + $label + "  " + $next)
}

$e2eVbs = Write-HiddenVbs "run_e2e.vbs" `
  ('powershell -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $Root "scripts\run_scheduled_e2e.ps1") + '"') $true
$cleanVbs = Write-HiddenVbs "run_clean_temp.vbs" `
  ($py + ' "' + (Join-Path $Root "scripts\cleanup_c_temp.py") + '" --days 2') $true
$orphanVbs = Write-HiddenVbs "run_clean_orphans.vbs" `
  ('powershell -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $Root "scripts\cleanup_orphan_browsers.ps1") + '"') $true
$supVbs = Write-HiddenVbs "run_supervisor.vbs" `
  ('powershell -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $Root "scripts\start_app_supervisor_detached.ps1") + '"') $false

# 1) 每日 09:00：确保 App 在线 + 浏览器 E2E 证据
Invoke-Schtasks @("/create", "/tn", "DGTF-BrowserE2E",
  "/tr", ('"' + $wscript + '" "' + $e2eVbs + '"'), "/sc", "DAILY", "/st", "09:00", "/f")
Show-Task "DGTF-BrowserE2E" "DGTF-BrowserE2E"

# 2) 每日 03:00：清 C 盘 Temp 里本项目 2 天前的测试临时目录
Invoke-Schtasks @("/create", "/tn", "DGTF_CleanC_Temp",
  "/tr", ('"' + $wscript + '" "' + $cleanVbs + '"'), "/sc", "DAILY", "/st", "03:00", "/f")
Show-Task "DGTF_CleanC_Temp" "DGTF_CleanC_Temp"

# 3) 每 30 分钟：清「父进程已死」的 msedgedriver + headless Edge 孤儿
Invoke-Schtasks @("/create", "/tn", "DGTF-CleanOrphans",
  "/tr", ('"' + $wscript + '" "' + $orphanVbs + '"'), "/sc", "MINUTE", "/mo", "30", "/f")
Show-Task "DGTF-CleanOrphans" "DGTF-CleanOrphans"

# 4) 登录时：拉起 App 总守护（幂等，已在跑则直接退出）。
#    ★ server.py 只在收到 Super Agent 请求时才 _ensure_app_supervisor()，
#    所以重启/重登后如果没人操作 App，就没有守护进程。
#    ONLOGON 计划任务需要管理员权限（实测 Access is denied），改用启动文件夹；
#    启动项用 VBS + 隐藏窗口，登录时**不闪黑窗**（旧的 .cmd 会闪）。
$startup = [Environment]::GetFolderPath("Startup")
$vbsPath = Join-Path $startup "DGTF-后台守护.vbs"
Copy-Item -LiteralPath $supVbs -Destination $vbsPath -Force
$oldCmd = Join-Path $startup "DGTF-后台守护.cmd"
if (Test-Path -LiteralPath $oldCmd) { Remove-Item -LiteralPath $oldCmd -Force }
Write-Host ("[ok] 启动文件夹: " + $vbsPath + "（已移除旧的 .cmd）")

if ($RunNow) {
  foreach ($n in @("DGTF-BrowserE2E", "DGTF_CleanC_Temp", "DGTF-CleanOrphans")) {
    & schtasks.exe /run /tn $n | Out-Null
    Write-Host ("[run] " + $n)
  }
  & (Join-Path $env:WINDIR "System32\wscript.exe") $supVbs
  Write-Host "[run] supervisor（无窗口）"
}

exit 0
