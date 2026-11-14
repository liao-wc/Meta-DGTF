# App V2.11.207 发布说明

日期：2026-11-14
主题：App 监督器 token 参数修复

## 问题

监督器启动 App 时传：

--token=<token>

当 token 以 '-' 开头时，argparse 将其误判为选项：

server.py: error: unrecognized arguments: -oT6e5...

监督器反复启动失败，App 在团队验收中途不可用，导致 team 套件失败。

## 修复

- 监督器启动 App 不再传 --token argv；
- App 从 dgtf_memory/.access_token 读取/共享口令；
- 避免 token 出现在进程列表；
- 健康探测仍使用 /api/ping。

## 验证

supervisor py_compile PASS
App /api/ping OK
App /api/health OK

全量 32/33 的唯一失败 team，根因是 App 中途被监督器失败拖死；
修复后已重启 App，下一轮全量复跑。

版本号 2.11.206 → 2.11.207，缓存标记 2.11.207-supervisor-token。
