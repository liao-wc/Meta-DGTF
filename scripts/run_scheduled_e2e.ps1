# daily browser E2E: ensure App, run gate, log
# ★ 2026-11-28 运维修复（该任务自 11-24 起每天 09:00 失败，Last Result=1，E2E 从未跑成）：
#   ① 本文件原来没有 UTF-8 BOM，却内含中文快捷方式名 —— Windows PowerShell 5.1
#      按 ANSI 读脚本，中文路径被读坏，Start-Process 报
#      「由于出现以下错误，无法运行此命令: 系统找不到指定的文件」，脚本直接 exit 1；
#   ② 原健康检查用了 -SkipCertificateCheck（PowerShell 6+ 才有），5.1 上参数绑定失败，
#      所以永远判「app down」。
#   现在：不再依赖桌面快捷方式，直接以子进程调仓库自带 scripts\start_app.ps1
#   （-NoBrowser -KeepToken：不弹浏览器，且不轮换口令，避免后面的轮询被 401）；
#   HTTPS 用 ServicePointManager 回调放行自签名证书（5.1 可用）；
#   健康判定要求 /api/health 的 JSON ok=true，而不是只看 HTTP 200。
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$Log = Join-Path $Root "logs\browser_e2e_scheduled.log"
New-Item -ItemType Directory -Force (Split-Path -Parent $Log) | Out-Null
function Log($m) { Add-Content -LiteralPath $Log -Value ((Get-Date).ToString("s") + " " + $m) -Encoding UTF8 }
# 计划任务的「起始目录」为空时会落在 System32：gate_browser_e2e.py 用
# Path(".").resolve() 当仓库根，必须先把工作目录切到仓库根，否则读不到 token。
Set-Location -LiteralPath $Root
# 计划任务以 GBK 控制台跑：不显式切 UTF-8 的话，python 子进程的 UTF-8 输出会被按 GBK
# 解码成乱码再写进日志（2026-11-28 实测）。这里统一子进程与宿主控制台编码。
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }

# ★ PS 5.1 的 System.Net 与 App 的 TLS 握手不兼容（实测「基础连接已经关闭: 发送时发生错误」），
#   健康探测统一交给 scripts\app_health_probe.py（urllib + 自签名放行，ok=true 才算健康）。
function Test-AppOk {
  try {
    & python (Join-Path $Root "scripts\app_health_probe.py") *> $null
    return ($LASTEXITCODE -eq 0)
  } catch { return $false }
}

try {
  $ok = Test-AppOk
  if (-not $ok) {
    Log "app not healthy; starting via scripts\start_app.ps1 -NoBrowser -KeepToken"
    $argList = @("-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 (Join-Path $Root "scripts\start_app.ps1"),
                 "-NoBrowser", "-KeepToken", "-HealthTimeoutSec", "90")
    try {
      $sp = Start-Process -FilePath "powershell" -ArgumentList $argList `
            -WorkingDirectory $Root -WindowStyle Hidden -PassThru
      $sp.WaitForExit(240000) | Out-Null
      Log ("start_app exit=" + $sp.ExitCode)
    } catch {
      Log ("start_app failed: " + $_.Exception.Message)
    }
    for ($i = 0; $i -lt 240; $i++) {
      Start-Sleep -Milliseconds 500
      if (Test-AppOk) { $ok = $true; break }
    }
  }
  Log ("health=" + $ok)
  if (-not $ok) { Log "App 仍不可用，跳过 browser E2E"; exit 1 }
  # ★ 2026-11-28：E2E 在机器忙时会在「SA 反馈列表」一步偶发 TimeoutException
  #   （该步要拉全量任务/结果）。日检是证据、不是发布门禁 —— 失败后隔 15s 重试一次，
  #   两次取最后一次结果，避免把负载抖动记成「功能坏了」。
  $code = 1
  for ($attempt = 1; $attempt -le 2; $attempt++) {
    $out = & python (Join-Path $Root "scripts\gate_browser_e2e.py") 2>&1
    $code = $LASTEXITCODE
    Log ("gate attempt=" + $attempt + " rc=" + $code)
    $out | ForEach-Object { Log ("  " + $_) }
    if ($code -eq 0) { break }
    if ($attempt -lt 2) { Start-Sleep -Seconds 15 }
  }
  exit $code
} catch {
  Log ("fatal: " + $_.Exception.Message)
  exit 1
}
