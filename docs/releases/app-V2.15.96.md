# App V2.15.96（2026-11-20）

## Super Agent守护开关绑定 SA 总守护
- App 的「Super Agent守护」开关现在同时控制 DSH 守护与 SA 总守护
  （`app_chief_guardian`）：
  - 关闭：写 `dgtf_memory/autonomy/STOP`，总守护心跳置 stopped，监督让出重启权；
  - 开启：清 STOP/PAUSE，总守护进程存活则恢复巡检，不在线则安全拉起 guard-only daemon。
- 新增 `GET/POST /api/sa/chief_guardian`（status / enabled）；
  `/api/dsh/guard` 状态响应带 `chief_guardian`；
  按钮按「DSH守护 + SA总守护」合并状态显示开/关，tooltip 展示总守护运行状态。

## 验证
- `node --check app.js`、`py_compile server.py`；
- 实测（2026-11-20 17:17）：
  - 开关关闭 → `autonomy/STOP` 写入、`/api/sa/chief_guardian` enabled=false/online=false；
  - 开关开启 → STOP 移除、1.5s 内总守护 online=true、DSH enabled=true；
  - 按钮按 DSH+SA总守护合并状态显示，tooltip 展示总守护状态。
