# 清理「自动化浏览器孤儿」：msedgedriver 的父进程（App / 测试脚本）已死，
# 但它和它拉起的 headless Edge 还挂着 —— 每次释出流程重启 App 都会留下这样一组，
# 积累后吃内存，并让 guard 一直报 headless_automation / selenium_automation。
#
# 判据（保守）：
#   1. 只处理 msedgedriver.exe；
#   2. 其父进程已不存在（App 被重启/被杀）；父进程还活着的一律不动；
#   3. 只杀该 driver 的整棵子进程树（它拉起的 Edge），不碰用户自己的 Edge
#      （用户 Edge 的 parent 是 explorer/msedge，不是我们的 driver）。
#
# 用法：
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\cleanup_orphan_browsers.ps1 -DryRun
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\cleanup_orphan_browsers.ps1
param(
  [switch]$DryRun,
  [int]$MinAgeMin = 1
)
$ErrorActionPreference = "Continue"
$log = Join-Path (Split-Path -Parent $PSScriptRoot) "tmp\cleanup_orphan_browsers.log"
New-Item -ItemType Directory -Force (Split-Path -Parent $log) | Out-Null
function Log($m) {
  $line = (Get-Date).ToString("s") + " " + $m
  Write-Output $line
  Add-Content -LiteralPath $log -Value $line -Encoding UTF8
}

$procs = Get-CimInstance Win32_Process
$byId = @{}
foreach ($p in $procs) { $byId[[int]$p.ProcessId] = $p }
$now = Get-Date

# 1) 找出父进程已死的 msedgedriver
$roots = @()
foreach ($p in $procs) {
  if ($p.Name -ne "msedgedriver.exe") { continue }
  $ppid = [int]$p.ParentProcessId
  $parentAlive = $byId.ContainsKey($ppid)
  if ($parentAlive) { continue }
  $ageMin = ($now - [datetime]$p.CreationDate).TotalMinutes
  if ($ageMin -lt $MinAgeMin) { continue }
  $roots += $p
}
if ($roots.Count -eq 0) {
  Log "orphan_drivers=0（无需清理）"
  exit 0
}

# 2) 收集每棵子进程树（driver 的所有后代）
function Get-Descendants([int]$rootPid) {
  $out = New-Object System.Collections.Generic.List[object]
  $queue = New-Object System.Collections.Generic.Queue[int]
  $queue.Enqueue($rootPid)
  while ($queue.Count -gt 0) {
    $cur = $queue.Dequeue()
    foreach ($c in $procs) {
      if ([int]$c.ParentProcessId -eq $cur) {
        # conhost 是控制台宿主，杀了可能牵连其它控制台程序，跳过不杀也不递归
        if ($c.Name -eq "conhost.exe") { continue }
        $out.Add($c)
        $queue.Enqueue([int]$c.ProcessId)
      }
    }
  }
  return $out
}

$allTargets = @()
foreach ($r in $roots) {
  $kids = Get-Descendants ([int]$r.ProcessId)
  $allTargets += $r
  $allTargets += $kids
  Log ("orphan driver pid=" + $r.ProcessId + " start=" + $r.CreationDate +
       " 子进程=" + $kids.Count)
}
$allTargets = $allTargets | Sort-Object { $_.ProcessId } -Unique

if ($DryRun) {
  foreach ($t in $allTargets) { Log ("WOULD KILL pid=" + $t.ProcessId + " " + $t.Name) }
  Log ("dry_run targets=" + $allTargets.Count)
  exit 0
}

$killed = 0
# 先杀叶子（浏览器），再杀 driver，避免 driver 重启浏览器
foreach ($t in ($allTargets | Sort-Object { $_.ProcessId } -Descending)) {
  try {
    Stop-Process -Id ([int]$t.ProcessId) -Force -ErrorAction Stop
    $killed++
  } catch {
    # 已退出/无权限：忽略
  }
}
Log ("done killed=" + $killed + " targets=" + $allTargets.Count)
exit 0
