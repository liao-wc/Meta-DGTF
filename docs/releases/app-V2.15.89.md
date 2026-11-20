# App V2.15.89（2026-11-20）

## 全局性能优化 Round 17（git status / config / 分层卡 / 备份列表缓存）
- `/api/git/status`：git status 在大仓约 0.5s，加 3s 缓存（多处轮询不再重复跑 4 个
  git 子进程）。
- `/api/config`：payload 里 `oi.stats()` 要扫几千份产物，冷建约 0.35s；展示缓存
  5s → 30s（配置页数据变化很慢；新建任务/改配置走后端写入，不受影响）。
- `/api/readout/hierarchy/latest`：分层卡内部缓存 15s → 120s（归档型读数，
  新产物很少含 hierarchy；`?fresh=1` 仍强制刷新）。
- `/api/backup/list`：加 10s 展示缓存（列表要对每个备份算 sha256，约 94ms）。
- 均为只读展示缓存，接口字段不变。

## 验证
- 收尾跑 App 全检 / 系统检查 / fast_gate / perf gate。
