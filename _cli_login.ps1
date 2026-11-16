# 交互式触发 codebuddy 登录，捕获授权 URL
$ErrorActionPreference = 'Continue'
Write-Output "=== codebuddy 交互登录 ==="
Write-Output "输入 /login 触发授权，把输出的授权 URL 复制出来"
& codebuddy
