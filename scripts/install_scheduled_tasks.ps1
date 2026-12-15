# 注册/刷新本项目依赖的 Windows 计划任务与登录启动项。
#
# ★ 无头约束（用户要求）：所有被自动拉起的外部命令一律经 wscript 隐藏窗口执行。
#   任务动作为 wscript.exe "scripts\hidden\run_*.vbs"；VBS 用
#   WScript.Shell.Run(cmd, 0, wait)：0=隐藏窗口；需要结果的任务 wait=True 并把
#   子进程退出码回传为任务 Last Result。
# ★ 任务用 XML 注册（而不是 schtasks 命令行），为了显式关掉「电池模式不启动/停止」：
#   命令行创建的默认是 Stop On Battery / No Start On Batteries，笔记本拔电源时
#   维护任务会被静默跳过。
param(
  [switch]$RunNow,
  # ★ 2026-12-13：登录自启默认**不安装**。用户立场是「没开 App 就别起进程」，
  #   而原脚本每次跑都会把 supervisor 的 vbs 塞进启动文件夹。
  #   要装必须显式 -InstallStartup（少数需要开箱自恢复的机器才用）。
  [switch]$InstallStartup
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
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$today = (Get-Date).ToString("yyyy-MM-dd")

function Write-HiddenVbs([string]$name, [string]$cmdLine, [bool]$wait) {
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
  # ★ 2026-12-13：原来用系统 ANSI（本机 GBK=936）写 .vbs，脚本里又含中文路径
  #   （D:\Meta-DGTF-道生三阶模型\...）。cscript 读 .vbs 的行为实测：UTF-16（带 BOM）
  #   与 UTF-8 都正常，GBK 字节按 ANSI 解释后中文路径被读坏 ⇒ 内层进程根本没起来，
  #   任务退出码 2（找不到文件）。实测 DGTF_CleanC_Temp 12-12 起每天 rc=2，
  #   日志整天没有记录（不是清理失败，是压根没执行）。
  #   改为 UTF-16 LE + BOM：Windows 脚本引擎的原生识别编码，换机换代码页都不会读坏。
  [IO.File]::WriteAllText($path, $sb.ToString(), [Text.Encoding]::Unicode)
  return $path
}

function New-HeadlessTask([string]$name, [string]$desc, [string]$triggers, [string]$vbs) {
  $xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>$desc</Description>
  </RegistrationInfo>
  <Triggers>$triggers</Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>$sid</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT2H</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>$wscript</Command>
      <Arguments>$vbs</Arguments>
    </Exec>
  </Actions>
</Task>
"@
  $tmp = Join-Path $env:TEMP ("dgtf_task_" + $name + ".xml")
  [IO.File]::WriteAllText($tmp, $xml, [Text.Encoding]::Unicode)
  & schtasks.exe /create /tn $name /xml $tmp /f | Out-Null
  if ($LASTEXITCODE -ne 0) { throw ("schtasks create 失败: " + $name + " rc=" + $LASTEXITCODE) }
  Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
  $v = schtasks.exe /query /tn $name /fo LIST /v 2>&1
  Write-Host ("[ok] " + $name + "  " +
    ($v | Select-String -Pattern "^Next Run Time:" | Select-Object -First 1).Line)
}

function Daily-Trigger([string]$time) {
  return ("<CalendarTrigger><StartBoundary>" + $today + "T" + $time +
          ":00</StartBoundary><Enabled>true</Enabled><ScheduleByDay>" +
          "<DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger>")
}
function Interval-Trigger([int]$minutes) {
  return ("<TimeTrigger><StartBoundary>" + $today + "T00:00:00</StartBoundary>" +
          "<Enabled>true</Enabled><Repetition><Interval>PT" + $minutes +
          "M</Interval><StopAtDurationEnd>false</StopAtDurationEnd></Repetition></TimeTrigger>")
}
function Weekly-Trigger([string]$day, [string]$time) {
  return ("<CalendarTrigger><StartBoundary>" + $today + "T" + $time +
          ":00</StartBoundary><Enabled>true</Enabled><ScheduleByWeek>" +
          "<WeeksInterval>1</WeeksInterval><DaysOfWeek><" + $day +
          "/></DaysOfWeek></ScheduleByWeek></CalendarTrigger>")
}

$e2eVbs = Write-HiddenVbs "run_e2e.vbs" `
  ('powershell -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $Root "scripts\run_scheduled_e2e.ps1") + '"') $true
$cleanVbs = Write-HiddenVbs "run_clean_temp.vbs" `
  ($py + ' "' + (Join-Path $Root "scripts\cleanup_c_temp.py") + '" --days 2') $true
$orphanVbs = Write-HiddenVbs "run_clean_orphans.vbs" `
  ('powershell -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $Root "scripts\cleanup_orphan_browsers.ps1") + '"') $true
$supVbs = Write-HiddenVbs "run_supervisor.vbs" `
  ('powershell -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $Root "scripts\start_app_supervisor_detached.ps1") + '"') $false
$emlVbs = Write-HiddenVbs "run_eml_gc.vbs" `
  ($py + ' "' + (Join-Path $Root "scripts\eml_gc_maintenance.py") + '"') $true
$baksVbs = Write-HiddenVbs "run_clean_edit_baks.vbs" `
  ($py + ' "' + (Join-Path $Root "scripts\cleanup_edit_backups.py") + '" --apply --keep 20 --days 7') $true
$backupVbs = Write-HiddenVbs "run_backup_scheduled.vbs" `
  ($py + ' "' + (Join-Path $Root "scripts\backup_scheduled.py") + '" --keep 14') $true
$dshHardVbs = Write-HiddenVbs "run_dsh_hard_restart.vbs" `
  ('powershell -NoProfile -ExecutionPolicy Bypass -File "' +
   (Join-Path $Root "scripts\dsh_hard_restart.ps1") + '"') $true

# 1) 每日 09:00：确保 App 在线 + 浏览器 E2E 证据
New-HeadlessTask "DGTF-BrowserE2E" "每日 09:00：App 探活 + 浏览器 E2E（无头）" `
  (Daily-Trigger "09:00") $e2eVbs

# 2) 每日 03:00：清 C 盘 Temp 里本项目 2 天前的测试临时目录
New-HeadlessTask "DGTF_CleanC_Temp" "每日 03:00：清理 C 盘 Temp 项目临时目录（无头）" `
  (Daily-Trigger "03:00") $cleanVbs

# 3) 每 30 分钟：清「父进程已死」的 msedgedriver + headless Edge 孤儿
New-HeadlessTask "DGTF-CleanOrphans" "每 30 分钟：清理自动化浏览器孤儿（无头）" `
  (Interval-Trigger 30) $orphanVbs

# 3.5) 每周日 04:00：EML 热记忆归档（只归档旧 episodic，semantic 永不删）+ 备份只留 1 份
New-HeadlessTask "DGTF-EmGC" "每周日 04:00：EML 热记忆归档 + 备份保留 1 份（无头）" `
  (Weekly-Trigger "Sunday" "04:00") $emlVbs

# 3.6) 每周日 04:30：清理旧「发布前快照」（edit_backups），保留最新 20 份 + 最近 7 天
New-HeadlessTask "DGTF-CleanEditBaks" "每周日 04:30：清理旧发布前快照（无头）" `
  (Weekly-Trigger "Sunday" "04:30") $baksVbs

# 3.7) 每日 03:30：加密备份（口令来自 .env 的 backup_password）+ 逐文件校验，保留最新 14 份
New-HeadlessTask "DGTF-Backup" "每日 03:30：加密备份 + 校验（无头）" `
  (Daily-Trigger "03:30") $backupVbs

# 3.8) 每 60 分钟：DSH 宿主卡死确认后才硬重启（无头，带 30 分钟冷却）
New-HeadlessTask "DGTF_DSH_HardRestart" "每 60 分钟：DSH 宿主卡死确认后硬重启（无头）" `
  (Interval-Trigger 60) $dshHardVbs

# 4) 登录时：拉起 App 总守护（幂等，已在跑则直接退出）。
#    ONLOGON 计划任务需要管理员（实测 Access is denied），走启动文件夹；
#    启动项用 VBS + 隐藏窗口，登录时**不闪黑窗**（旧的 .cmd 会闪）。
$startup = [Environment]::GetFolderPath("Startup")
$vbsPath = Join-Path $startup "DGTF-后台守护.vbs"
$oldCmd = Join-Path $startup "DGTF-后台守护.cmd"
if ($InstallStartup) {
  Copy-Item -LiteralPath $supVbs -Destination $vbsPath -Force
  Write-Host ("[ok] 启动文件夹: " + $vbsPath + "（已移除旧的 .cmd）")
} else {
  # 默认按需模式：清掉历史装上的登录自启，避免「没开 App 却在后台拉守护」。
  foreach ($f in @($vbsPath, $oldCmd)) {
    if (Test-Path -LiteralPath $f) {
      Remove-Item -LiteralPath $f -Force
      Write-Host ("[ok] 已移除登录自启: " + $f + "（按需模式；要恢复用 -InstallStartup）")
    }
  }
}

if ($RunNow) {
  foreach ($n in @("DGTF-BrowserE2E", "DGTF_CleanC_Temp", "DGTF-CleanOrphans", "DGTF-EmGC", "DGTF-CleanEditBaks", "DGTF-Backup", "DGTF_DSH_HardRestart")) {
    & schtasks.exe /run /tn $n | Out-Null
    Write-Host ("[run] " + $n)
  }
  & $wscript $supVbs
  Write-Host "[run] supervisor（无窗口）"
}

exit 0
