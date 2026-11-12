# App V2.11.24（2026-11-12）

## 主题

修复 DSH 重启后 App「DSH 接管失败 / WinError 10061」。

## 改动

- DSH Web 端口发现增加兜底：扫描本地 TCP ESTABLISHED 连接，并用带签名 cookie 的 DSH RPC 校验。
- 解决 DSH 监听 socket 由 Electron 托管、netstat 不显示 LISTENING（PID=0）时 App 找不到新端口的问题。
- 保留 dsh_web_url.txt 作为快速路径；成功探测后自动更新。

## 验证

- App /api/dsh/governed dry-run：ok=true。
- app_version_check：PASS。
- file_integrity_check：bad=0。
