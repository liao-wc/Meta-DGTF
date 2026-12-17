# App V2.16.650

## 修复：项目状态双解析导致生态健康永久 degraded

### 背景

SA 日报连续多轮把 `auto-agi-demo` 等 demo 项目判为 `failed_tasks / stale`、
生态健康分数卡在 65。排查发现：
- `docs/TASKS.json` 保留立项时的旧手工任务（全 failed）；
- `docs/TASK_STATE.json` 才是自主交付后的真实终态（全 done）；
`project_memory.index_projects()` 只读前者，于是同一个「任务状态」有两处解析，
项目永久卡在 failed，没有可执行的修复动作。

### 修复

- `dgtf_engine/sa/project_memory.py::index_projects()`：`TASK_STATE.json` 存在且有 tasks 时
  作为状态真相源（dict/list 两种形态都支持，`done` 归一为 `completed`）；
  没有该文件时保持 TASKS.json 原行为。
- `scripts/test_project_state_priority.py` 3/3（旧行为保持、状态覆盖、portfolio 不再扣 failed 分）。

### 验证

- 真实项目：`auto-agi-demo` 从 failed(4) → completed(3)；`deliver-fullstack-demo` 等
  无 TASK_STATE.json 的项目仍按旧清单判 failed（不掩盖真实失败）；
  `portfolio.overall` 75.9，failed 从 4 降到 2。
- `fast_gate` 61/61；`selftest` 627/627；SA runtime 30/30；eval 9/9。

### 影响面 / 回滚

- 只改项目状态索引口径，不改任务源数据；回滚需还原 `index_projects()` 的读取优先级，回退版本。
