# App V2.16.86（2026-11-24）

## SA 在线守护 watchdog
- 新增 watchdog：检测 App health，离线时自动拉起 pythonw server，最多等 45 秒。
- 新增 GET/POST /api/self/watchdog（状态/确保在线）。
- Self Kernel 增加 watchdog 能力。
- 实测当前 App 在线，ensure_online 返回 action=none。