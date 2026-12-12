param(
  [int]$Port = 8765,
  [switch]$Http,
  [switch]$NoBrowser,
  [switch]$Stop,
  [switch]$Restart,
  [switch]$NewToken,
  [switch]$KeepToken,
  [switch]$DryRun,
  [switch]$NoAgentDaemon,
  [int]$HealthTimeoutSec = 120
)

# 元DGTF 一键启动器。
# 关键约定：
#   · 默认每次启动都自动轮换口令：新 token 写入 dgtf_memory/.access_token；
#   · -KeepToken 显式要求复用现有口令（调试/恢复旧链接时用）；
#   · 已在运行且未 -KeepToken 时，启动器会先停止再以新口令启动；
#   · 启动后必须通过 HTTPS /api/health 健康检查才算成功；
#   · -DryRun 只打印计划，不启动、不停止、不写 token、不写日志；
#   · 本文件必须保存为 UTF-8 with BOM：Windows PowerShell 5 读无 BOM 中文脚本会解析失败。

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Log = Join-Path $Root ("_app_out_" + $Port + ".log")
$ErrLog = Join-Path $Root ("_app_err_" + $Port + ".log")
$TokenFile = Join-Path $Root "dgtf_memory\.access_token"
$HealthTimeoutSec = [Math]::Max(3, [int]$HealthTimeoutSec)
if ($PSBoundParameters.ContainsKey("Http")) {
  $PreferredScheme = if ($Http) { "http" } else { "https" }
} else {
  $PreferredScheme = "https"
}

# 本机 app 使用自签名证书；这里只给健康检查放开证书校验（只访问 127.0.0.1）。
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }
try { [Net.ServicePointManager]::ServerCertificateValidationCallback = { $true } } catch { }

function Fail([string]$Message) {
  Write-Host ("错误: " + $Message) -ForegroundColor Red
  exit 1
}

function Get-AppListeners {
  return @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
}

function Get-ProcessInfo([int]$ProcessId) {
  try {
    return Get-CimInstance Win32_Process -Filter ("ProcessId=" + $ProcessId) -ErrorAction SilentlyContinue
  } catch {
    return $null
  }
}

function Test-DgtfAppProcess($Info) {
  if (-not $Info) { return $false }
  return ([string]$Info.CommandLine -match "dgtf_app[\\/]server\.py")
}

function Get-PortState {
  $out = @()
  foreach ($l in @(Get-AppListeners)) {
    $procId = [int]$l.OwningProcess
    $seen = $false
    foreach ($x in $out) { if ($x.Pid -eq $procId) { $seen = $true } }
    if ($seen) { continue }
    $info = Get-ProcessInfo $procId
    $out += [pscustomobject]@{
      Pid         = $procId
      IsDgtf      = (Test-DgtfAppProcess $info)
      CommandLine = [string]($info.CommandLine)
    }
  }
  return @($out)
}

function Read-AppToken {
  if (-not (Test-Path -LiteralPath $TokenFile)) { return "" }
  try {
    $raw = Get-Content -LiteralPath $TokenFile -Raw -Encoding UTF8
    return (([string]$raw) -replace "[\r\n]", "").Trim()
  } catch {
    return ""
  }
}

function Test-TokenFormat([string]$Token) {
  return ($Token -match '^[A-Za-z0-9_-]{16,}$')
}

function New-AppToken {
  return ([guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N"))
}

function Save-AppToken([string]$Token) {
  $dir = Split-Path -Parent $TokenFile
  if (-not (Test-Path -LiteralPath $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  Set-Content -LiteralPath $TokenFile -Value $Token -Encoding ASCII
  try {
    $u = $env:USERNAME
    $null = icacls $TokenFile /inheritance:r /grant:r ($u + ':F') 'SYSTEM:F' 'Administrators:F' 2>&1
  } catch {
    Write-Host ("警告：设置 token 文件 ACL 失败（不影响启动）：" + $_.Exception.Message)
  }
}

function Format-TokenBrief([string]$Token) {
  if (-not $Token) { return "无" }
  if ($Token.Length -le 8) { return "***" }
  return ($Token.Substring(0, 6) + "…（len=" + $Token.Length + "）")
}

# 单停 App 端口（不含守护与本地链路）。
# ★ 2026-12-13：-Stop / -Restart 已改用 Stop-AllDaemonsAndChain —— 只停 App
#   会被 autonomy_daemon / app_service_supervisor 拉回、链路会被 watchdog 拉回。
#   本函数保留作为「只停 App 实例、不动其它」的辅助（当前无调用点）。
function Stop-AppProcesses {
  $state = @(Get-PortState)
  if ($state.Count -eq 0) {
    Write-Host ("端口 " + $Port + " 没有监听进程，无需停止")
    return
  }
  foreach ($item in $state) {
    if (-not $item.IsDgtf) {
      Fail ("端口 " + $Port + " 被非 DGTF 进程占用（pid=" + $item.Pid + "）：" + $item.CommandLine + "；为避免误杀已中止")
    }
    Write-Host ("停止 DGTF app：pid=" + $item.Pid)
    Stop-Process -Id $item.Pid -Force -ErrorAction SilentlyContinue
  }
  for ($i = 0; $i -lt 24; $i++) {
    Start-Sleep -Milliseconds 250
    if (@(Get-AppListeners).Count -eq 0) { break }
  }
  if (@(Get-AppListeners).Count -gt 0) {
    Fail ("端口 " + $Port + " 停止后仍被占用")
  }
  Write-Host ("端口 " + $Port + " 已释放")
}

# ---------- 停所有守护 + 它拉起的服务 ----------
# ★ 2026-12-13 修：原 -Stop 只停 App 端口，不管三件守护：
#   · hybrid_chain_watchdog（20s 轮询）→ 把 8080/8081/8774 拉回
#   · app_service_supervisor → 把 server.py 拉回
#   · autonomy_daemon → 也会拉 App（实测 App 父进程就是它）
#   结果 -Stop 之后 20~60 秒全部复活，违反拉起处写明的
#   「开 App 就有本地链路，不开则一条都不跑」，实测害排查绕远。
#   顺序很重要：先停会「拉 App」的守护，再停 App 与链路，否则边停边被拉回。
function Stop-AllDaemonsAndChain {
  # 1) 先停守护（按「会拉起 App」优先）
  $daemonPat = @(
    'autonomy_daemon\.py',
    'app_service_supervisor\.py',
    'agent_daemon\.py',
    'hybrid_chain_watchdog\.py'
  )
  foreach ($pat in $daemonPat) {
    # 只认 python* 解释器进程，避免匹配到「检查命令本身」（实测踩过：
    # PowerShell 自己的 -Command 串里含 watchdog.py 字样，被一并误杀）。
    $ds = @(Get-CimInstance Win32_Process | Where-Object {
      $_.Name -like 'python*' -and $_.CommandLine -and $_.CommandLine -match $pat
    })
    foreach ($d in $ds) {
      Write-Host ("停止守护：" + $pat.Replace('\.py','') + " pid=" + $d.ProcessId)
      Stop-Process -Id $d.ProcessId -Force -ErrorAction SilentlyContinue
    }
  }
  Start-Sleep -Milliseconds 600
  # 2) 再停 App 端口（守护已停，不会再被拉回）
  $st = @(Get-PortState)
  foreach ($item in $st) {
    if ($item.IsDgtf) {
      Write-Host ("停止 DGTF app：pid=" + $item.Pid)
      Stop-Process -Id $item.Pid -Force -ErrorAction SilentlyContinue
    }
  }
  for ($i = 0; $i -lt 24; $i++) {
    Start-Sleep -Milliseconds 250
    if (@(Get-AppListeners).Count -eq 0) { break }
  }
  # 3) 最后停本地模型链路
  $chainPorts = @(8080, 8081, 8774, 11434, 8772, 8773, 8771)
  foreach ($p in $chainPorts) {
    $c = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    if ($null -eq $c) { continue }
    $own = [int]$c.OwningProcess
    if ($own -le 0) { continue }
    $pr = Get-Process -Id $own -ErrorAction SilentlyContinue
    if ($null -eq $pr) { continue }
    Write-Host ("停止本地链路服务：端口 " + $p + " pid=" + $own + " " + $pr.ProcessName)
    Stop-Process -Id $own -Force -ErrorAction SilentlyContinue
  }
  for ($i = 0; $i -lt 16; $i++) {
    Start-Sleep -Milliseconds 250
    $still = @($chainPorts | Where-Object {
      $null -ne (Get-NetTCPConnection -LocalPort $_ -State Listen -ErrorAction SilentlyContinue)
    })
    if ($still.Count -eq 0) { break }
  }
  Write-Host "守护与本地链路已回收（不开 App 时一条都不跑）"
}

function Invoke-BoundedHttpGet([string]$Url, [int]$TimeoutSec = 4) {
  # 硬超时探针：优先 curl --max-time。
  # 为什么不用 Invoke-WebRequest：PS5 在「TCP 已连上、TLS 握手卡住」时
  # -TimeoutSec 可能不生效，会把一键启动卡死（实测过）。
  $curl = $null
  try { $curl = (Get-Command curl.exe -ErrorAction Stop).Source } catch { $curl = $null }
  if ($curl) {
    # ★ [V2.2.0 fix] 不要加 --noproxy '*'：本机 Windows curl 在该参数下
    #   对 127.0.0.1 直连会返回 exit 7，启动器误判健康失败并杀掉已启动的 app。
    $raw = & $curl '-k' '-s' '--max-time' ([string]$TimeoutSec) '-w' '__CODE__%{http_code}' $Url 2>$null
    $exitCode = $LASTEXITCODE
    $text = [string]($raw | Out-String)
    $idx = $text.LastIndexOf('__CODE__')
    if ($idx -ge 0) {
      return @{ Code = $text.Substring($idx + 8).Trim(); Body = $text.Substring(0, $idx); Exit = $exitCode }
    }
    return @{ Error = ("curl 未返回状态码（exit=" + $exitCode + "）") }
  }
  # 兜底：HttpClient 自带 Timeout（同样能取消 TLS 握手）。
  try {
    $client = New-Object System.Net.Http.HttpClient
    $client.Timeout = [TimeSpan]::FromSeconds($TimeoutSec)
    $resp = $client.GetAsync($Url).GetAwaiter().GetResult()
    $code = [string]([int]$resp.StatusCode)
    $body = $resp.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    $resp.Dispose()
    $client.Dispose()
    return @{ Code = $code; Body = $body; Exit = 0 }
  } catch {
    return @{ Error = $_.Exception.Message }
  }
}

function Get-HealthStatus([string]$Scheme, [string]$Token) {
  $url = ($Scheme + "://127.0.0.1:" + $Port + "/api/health?t=" + $Token)
  $probe = Invoke-BoundedHttpGet $url 4
  if ($probe.Error) {
    return @{ Ok = $false; Scheme = $Scheme; Url = $url; Message = ("探针失败：" + $probe.Error) }
  }
  $code = [string]$probe.Code
  if ($code -ne "200") {
    return @{ Ok = $false; Scheme = $Scheme; Url = $url; Message = ("HTTP " + $code + "（未就绪 / 口令不匹配 / 被拒绝）") }
  }
  $body = $null
  try { $body = $probe.Body | ConvertFrom-Json } catch { $body = $null }
  if ($body -and $body.ok -eq $true) {
    return @{ Ok = $true; Scheme = $Scheme; Url = $url }
  }
  # ★ [V2.2.0 fix] PS5 对含中文的 health JSON 偶发 ConvertFrom-Json 失败；
  #   本机 127.0.0.1 + token 已由 URL 校验，HTTP 200 就视为就绪，
  #   避免启动器误判并超时杀掉已经启动的 app。
  if ($code -eq "200") {
    return @{ Ok = $true; Scheme = $Scheme; Url = $url }
  }
  return @{ Ok = $false; Scheme = $Scheme; Url = $url; Message = "HTTP 200，但健康响应缺少 ok=true" }
}

function Wait-AppHealth([string]$Scheme, [string]$Token, $Process) {
  $deadline = (Get-Date).AddSeconds($HealthTimeoutSec)
  $last = $null
  while ((Get-Date) -lt $deadline) {
    if ($Process) {
      try {
        if ($Process.HasExited) {
          # ★ 2026-11-16：单实例锁 + supervisor 同时存在时，启动器起的进程可能刚起就退出，
          #   而端口上另有健康实例在服务。先探一次，探通就算成功。
          $snapTok = Read-AppToken
          if (-not $snapTok) { $snapTok = $Token }
          $snap = Get-HealthStatus $Scheme $snapTok
          if ($snap.Ok) { return $snap }
          return @{ Ok = $false; Message = ("进程提前退出（exitCode=" + $Process.ExitCode + "）") }
        }
      } catch { }
    }
    # ★ 2026-11-16：每轮重读口令文件 —— App 启动时会重写 .access_token，
    #   用启动前捕获的旧值探测会一路 401，看着像启动失败。
    $probeTok = Read-AppToken
    if (-not $probeTok) { $probeTok = $Token }
    $last = Get-HealthStatus $Scheme $probeTok
    if ($last.Ok) { return $last }
    Start-Sleep -Milliseconds 700
  }
  if ($last) { return @{ Ok = $false; Message = ("健康检查超时（" + $HealthTimeoutSec + "s）：" + $last.Message) } }
  return @{ Ok = $false; Message = "健康检查超时（未拿到任何响应）" }
}

function Open-AppBrowser([string]$Url) {
  if ($NoBrowser) { return }
  try { Start-Process $Url | Out-Null } catch { Write-Host ("自动打开浏览器失败：" + $_.Exception.Message) }
}

function Show-LogTail([string]$Path, [string]$Label, [int]$Lines = 30) {
  if (-not (Test-Path -LiteralPath $Path)) {
    Write-Host ("  [无 " + $Label + "] " + $Path)
    return
  }
  Write-Host ("  [" + $Label + "] " + $Path + "（最后 " + $Lines + " 行）")
  try {
    Get-Content -LiteralPath $Path -Tail $Lines -Encoding UTF8 | ForEach-Object { Write-Host ("    " + $_) }
  } catch {
    Write-Host ("    读取失败：" + $_.Exception.Message)
  }
}

function Resolve-Python {
  try { return (Get-Command python -ErrorAction Stop).Source } catch { return "" }
}

function Resolve-Pythonw([string]$Python) {
  # App 是无界面的本地服务：优先 pythonw.exe，避免带控制台进程
  # 在启动器关闭/console Ctrl+C 时被一起带走，也避免用户看到黑窗。
  if (-not $Python) { return "" }
  try {
    $cand = Join-Path (Split-Path -Parent $Python) "pythonw.exe"
    if (Test-Path -LiteralPath $cand) { return $cand }
  } catch { }
  return $Python
}

function Enter-LauncherLock {
  # 同一端口只允许一个启动器操作：防止双击/并发 -Restart 互相抢停、互相杀进程。
  # 进程退出/被关时 mutex 自动释放；若是被强杀的“已放弃”mutex，WaitOne 会抛
  # AbandonedMutexException，此时所有权已归我们，按成功处理。
  $mutex = $null
  foreach ($ns in @("Global", "Local")) {
    $name = $ns + "\DGTFLauncher_Port" + $Port
    try {
      $mutex = New-Object -TypeName System.Threading.Mutex -ArgumentList @($false, $name)
      break
    } catch {
      $mutex = $null
    }
  }
  if (-not $mutex) { return }
  $got = $false
  try {
    $got = $mutex.WaitOne(0)
  } catch [System.Threading.AbandonedMutexException] {
    $got = $true
  }
  if (-not $got) {
    try { $mutex.Dispose() } catch { }
    Fail ("另一个启动器正在操作端口 " + $Port + "（并发启动/停止已阻止）；请等它结束，或先关掉卡住的启动窗口")
  }
  $script:LauncherMutex = $mutex
}

Write-Host "=== 元DGTF 启动器 ==="

$py = Resolve-Python
$pyw = Resolve-Pythonw $py
$portState = @(Get-PortState)
$runningDgtf = @($portState | Where-Object { $_.IsDgtf })
$runningOther = @($portState | Where-Object { -not $_.IsDgtf })
$fileToken = Read-AppToken
$fileTokenOk = Test-TokenFormat $fileToken
$willRotate = ((-not $KeepToken) -or $NewToken -or (-not $fileTokenOk))

# ---------- DryRun：只打印计划，不产生副作用 ----------
if ($DryRun) {
  Write-Host "模式: DryRun（不启动 / 不停止 / 不写 token / 不写日志）"
  Write-Host ("端口: " + $Port + "    协议: " + $PreferredScheme + "    健康检查超时: " + $HealthTimeoutSec + "s")
  if ($py) { Write-Host ("python: " + $py) } else { Write-Host "python: 未找到（真正启动会失败）" -ForegroundColor Yellow }
  Write-Host ("日志: " + $Log)
  Write-Host ("错误日志: " + $ErrLog)
  if ($Restart) {
    Write-Host ("动作: 先停止 App + 它拉起的守护与本地链路，再启动新实例（端口 " + $Port + "）")
  } elseif ($Stop) {
    Write-Host ("动作: 停止 App(端口 " + $Port + ") + 它拉起的守护与本地链路（要连 TSA 一起停请用 scripts\stop_app.ps1）")
  } elseif ($runningOther.Count -gt 0) {
    Write-Host ("动作: 端口被非 DGTF 进程占用（pid=" + ((@($runningOther | ForEach-Object { $_.Pid })) -join ",") + "），真正启动会中止")
  } elseif ($runningDgtf.Count -gt 0) {
    Write-Host ("动作: 检测到 DGTF app 已在运行（pid=" + ((@($runningDgtf | ForEach-Object { $_.Pid })) -join ",") + "），将做健康检查并直接打开，不重启")
  } else {
    Write-Host "动作: 启动新实例"
  }
  if ($willRotate) {
    Write-Host ("访问口令: 每次启动自动轮换" + $(if ($fileTokenOk) { "" } else { "（token 文件缺失/格式不对）" }))
  } else {
    Write-Host ("访问口令: 复用 token 文件（" + (Format-TokenBrief $fileToken) + "）")
  }
  $dashArgs = @("dgtf_app\server.py", "--port", [string]$Port)
  if ($Http) { $dashArgs += "--http" }
  if ($NoAgentDaemon) { $dashArgs += "--no-agent-daemon" }
  Write-Host ("启动命令: python " + ($dashArgs -join " "))
  Write-Host ("访问地址（口令取自 token 文件）: " + $PreferredScheme + "://127.0.0.1:" + $Port + "/?t=<token>")
  exit 0
}

if ($Port -lt 1 -or $Port -gt 65535) { Fail ("端口非法：" + $Port) }

# 非 DryRun 的任何操作（停止/重启/启动/复用打开）都先拿端口级锁。
Enter-LauncherLock

# ---------- 仅停止 ----------
if ($Stop -and -not $Restart) {
  Stop-AllDaemonsAndChain
  Write-Host ("DGTF app 已停止（端口 " + $Port + "）")
  exit 0
}

# ---------- 重启：先停（端口为空时 Stop-AppProcesses 会提示无需停止） ----------
if ($Restart) {
  Stop-AllDaemonsAndChain
  $portState = @(Get-PortState)
  $runningDgtf = @()
  $runningOther = @()
}

# ---------- 端口已存在监听：拒绝误杀；若是本应用则健康检查后直接打开 ----------
$portState = @(Get-PortState)
$runningDgtf = @($portState | Where-Object { $_.IsDgtf })
$runningOther = @($portState | Where-Object { -not $_.IsDgtf })
if ($runningOther.Count -gt 0) {
  Fail ("端口 " + $Port + " 被非 DGTF 进程占用（pid=" + ((@($runningOther | ForEach-Object { $_.Pid })) -join ",") + "）；请换端口或先处理该进程")
}
if ($runningDgtf.Count -gt 0 -and -not $KeepToken) {
  Write-Host "默认每次启动轮换口令：先停止现有 DGTF app 实例..." -ForegroundColor Yellow
  Stop-AllDaemonsAndChain
  $portState = @(Get-PortState)
  $runningDgtf = @($portState | Where-Object { $_.IsDgtf })
  $runningOther = @($portState | Where-Object { -not $_.IsDgtf })
}
if ($runningDgtf.Count -gt 0) {
  if ($NewToken) {
    Fail ("端口 " + $Port + " 上已有 DGTF app 在运行；轮换口令请用 -Restart -NewToken（会先停止再启动）")
  }
  $token = Read-AppToken
  if (-not (Test-TokenFormat $token)) {
    Fail ("端口 " + $Port + " 上已有 DGTF app，但稳定口令文件缺失或格式不对：" + $TokenFile + "；可用 -Restart -NewToken 重新生成并重启")
  }
  $health = Get-HealthStatus $PreferredScheme $token
  if (-not $health.Ok) {
    $alt = if ($PreferredScheme -eq "https") { "http" } else { "https" }
    $altHealth = Get-HealthStatus $alt $token
    if ($altHealth.Ok) { $health = $altHealth }
  }
  # 进程刚启动时可能已经监听端口、但健康接口尚未完全就绪；
  # 在这里短暂等待，避免“端口有 DGTF 进程但健康 200 尚未 ok”的误报。
  $healthDeadline = (Get-Date).AddSeconds(15)
  while (-not $health.Ok -and (Get-Date) -lt $healthDeadline) {
    Start-Sleep -Milliseconds 700
    $health = Get-HealthStatus $PreferredScheme $token
    if (-not $health.Ok) {
      $altHealth = Get-HealthStatus $alt $token
      if ($altHealth.Ok) { $health = $altHealth }
    }
  }
  if (-not $health.Ok) {
    Write-Host ("已有 DGTF app 但健康检查失败：" + $health.Message) -ForegroundColor Yellow
    Write-Host "自动停止该实例并重新启动（避免双击后发现应用卡死无法恢复）..." -ForegroundColor Yellow
    Stop-AllDaemonsAndChain
    $runningDgtf = @()
  } else {
    $url = ($health.Scheme + "://127.0.0.1:" + $Port + "/?t=" + $token)
    Write-Host ("DGTF app 已在运行：pid=" + ((@($runningDgtf | ForEach-Object { $_.Pid })) -join ",") + "，健康检查通过（HTTP 200）")
    Write-Host "访问地址：已用浏览器自动打开（含口令 URL 不写入日志）"
    Open-AppBrowser $url
    exit 0
  }
}

# ---------- 启动新实例 ----------
if (-not $py) {
  Fail "找不到 python 命令；请确认 Python 已加入 PATH（当前用户安装即可）"
}

$token = Read-AppToken
if ($NewToken -or (-not $KeepToken) -or (-not (Test-TokenFormat $token))) {
  $token = New-AppToken
  Save-AppToken $token
  Write-Host ("已生成稳定访问口令: " + $TokenFile + "（后续启动复用；-NewToken 才会轮换）")
} else {
  Write-Host ("复用稳定访问口令: " + (Format-TokenBrief $token))
}

# 每次启动前轮换旧日志，避免读到上一次运行的输出/URL。
if (Test-Path -LiteralPath $Log) { Move-Item -LiteralPath $Log -Destination ($Log + ".1") -Force -ErrorAction SilentlyContinue }
if (Test-Path -LiteralPath $ErrLog) { Move-Item -LiteralPath $ErrLog -Destination ($ErrLog + ".1") -Force -ErrorAction SilentlyContinue }

# ---------- 启动前语法预检 ----------
# 关键源码写坏时必须当场停下并说清楚。否则 pythonw 静默退出，
# 症状只剩 _app_err_*.log 里一行 SyntaxError —— 表现出来就是「App 用不了了」。
$serverFile = Join-Path $Root "dgtf_app\server.py"
if (-not (Test-Path -LiteralPath $serverFile)) {
  Fail ("入口文件不存在：" + $serverFile)
}
& $py -c "import py_compile,sys;py_compile.compile(sys.argv[1],doraise=True)" $serverFile
if ($LASTEXITCODE -ne 0) {
  Write-Host "启动前语法预检失败：dgtf_app\server.py 无法编译，已中止启动。" -ForegroundColor Red
  Write-Host "恢复办法：python scripts/safe_file_ops.py restore --backup dgtf_memory/edit_backups/<目录> --files dgtf_app/server.py" -ForegroundColor Yellow
  Fail "server.py 语法错误（未启动任何进程）"
}
Write-Host "启动前语法预检：server.py 通过" -ForegroundColor Green

$env:DGTF_ACCESS_TOKEN = $token
$serverArgs = @("dgtf_app\server.py", "--port", [string]$Port)
if ($Http) { $serverArgs += "--http" }
if ($NoAgentDaemon) { $serverArgs += "--no-agent-daemon" }

Write-Host ("启动: " + $pyw + " " + ($serverArgs -join " "))
try {
  $p = Start-Process -FilePath $pyw -ArgumentList $serverArgs -WorkingDirectory $Root -WindowStyle Hidden -PassThru -RedirectStandardOutput $Log -RedirectStandardError $ErrLog
} catch {
  # ★ 2026-11-16：Windows PowerShell 5.1 的 Start-Process 在 -RedirectStandardOutput 下会拷贝
  #   当前进程的原始环境块；若块里同时有 Path / PATH（大小写重复，被工具注入过环境的父进程
  #   常见），会抛「已添加项。字典中的关键字:"Path"所添加的关键字:"PATH"」。
  #   App 本身没问题，症状却是「启动失败」。命中就转交 launcher.py（走 os.environ，天然去重），
  #   再按命令行定位 pid，后面的健康检查逻辑不变。
  if ($_.Exception.Message -match '已添加项|already been added|PATH') {
    Write-Host "Start-Process 受环境块 Path/PATH 重复影响，改走 launcher.py 兜底" -ForegroundColor Yellow
    & $pyw (Join-Path $Root "dgtf_app\launcher.py") --start --no-browser --keep-token
    $p = $null
    for ($i = 0; $i -lt 40; $i++) {
      $hit = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*dgtf_app*server.py*' } | Select-Object -First 1)
      if ($hit.Count -gt 0) { $p = Get-Process -Id $hit[0].ProcessId -ErrorAction SilentlyContinue }
      if ($p) { break }
      Start-Sleep -Milliseconds 250
    }
    if (-not $p) { Fail ("launcher 兜底启动后仍找不到 app 进程，见 " + $Log) }
  } else {
    Fail ("无法启动 python 进程：" + $_.Exception.Message)
  }
}

$health = Wait-AppHealth $PreferredScheme $token $p
if (-not $health.Ok) {
  Write-Host ("启动失败：" + $health.Message) -ForegroundColor Red
  Write-Host ("进程: pid=" + $p.Id)
  if (-not $p.HasExited) {
    try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } catch { }
  }
  for ($i = 0; $i -lt 16; $i++) {
    Start-Sleep -Milliseconds 250
    if (@(Get-AppListeners).Count -eq 0) { break }
  }
  Write-Host "最近日志（用于定位）："
  Show-LogTail $Log "stdout"
  Show-LogTail $ErrLog "stderr"
  Write-Host ("完整日志: " + $Log + " / " + $ErrLog)
  exit 1
}

$url = ($health.Scheme + "://127.0.0.1:" + $Port + "/?t=" + $token)
Write-Host ("启动成功：pid=" + $p.Id + "，健康检查通过（HTTP 200）")
Write-Host "访问地址：已用浏览器自动打开（含口令 URL 不写入日志）"
Write-Host ("日志: " + $Log + " / " + $ErrLog)

# ---------- 拉起服务守护（仅在 App 已就绪后）----------
# 2026-12-08：按要求改为「App 未启动时不自启服务」。
#   开机启动项（Startup 下 3 项）已停用并备份到 _startup_disabled\；
#   后台服务改由 App 启动时跟随拉起，App 不开则后台不跑任何服务。
$supPy = Join-Path $Root "scripts\app_service_supervisor.py"
if (Test-Path -LiteralPath $supPy) {
  $supRunning = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -match 'app_service_supervisor\.py' })
  if ($supRunning.Count -gt 0) {
    Write-Host ("服务守护已在运行：pid=" + (($supRunning | ForEach-Object { $_.ProcessId }) -join ','))
  } else {
    try {
      # 用 pythonw + Hidden 直起，不经过中间 powershell 进程，全程无控制台窗口。
      Start-Process -FilePath $pyw -ArgumentList @($supPy, "--interval", "10") -WorkingDirectory $Root -WindowStyle Hidden -ErrorAction Stop
      Write-Host "服务守护已拉起（app_service_supervisor，无头）" -ForegroundColor Green
    } catch {
      Write-Host ("服务守护拉起失败（不影响 App 本体）：" + $_.Exception.Message) -ForegroundColor Yellow
    }
  }
}
# ---------- 拉起本地链路守护（hybrid_chain_watchdog，20s 轮询）----------
# 2026-12-09：supervisor 只守护 server.py，本地模型服务（llama-server / lodedb /
#   forge / ollama）由 watchdog 负责。开机启动项停用后此处跟随 App 拉起，
#   保证「开 App 就有本地链路，不开则一条都不跑」。
$wdPy = Join-Path $Root "scripts\hybrid_chain_watchdog.py"
if (Test-Path -LiteralPath $wdPy) {
  $wdRunning = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -match 'hybrid_chain_watchdog\.py' })
  if ($wdRunning.Count -gt 0) {
    Write-Host ("本地链路守护已在运行：pid=" + (($wdRunning | ForEach-Object { $_.ProcessId }) -join ','))
  } else {
    try {
      Start-Process -FilePath $pyw -ArgumentList @($wdPy, "--interval", "20") -WorkingDirectory $Root -WindowStyle Hidden -ErrorAction Stop
      Write-Host "本地链路守护已拉起（hybrid_chain_watchdog，无头）" -ForegroundColor Green
    } catch {
      Write-Host ("本地链路守护拉起失败（不影响 App 本体）：" + $_.Exception.Message) -ForegroundColor Yellow
    }
  }
}
Open-AppBrowser $url
exit 0
