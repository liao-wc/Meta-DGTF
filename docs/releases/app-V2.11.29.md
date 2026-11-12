# App 2.11.29（2026-11-12，MINOR · DSH 韧性）

## 主题

DSH 一挂 Super Agent 就完全不能用。这次把这条依赖拆成三层：
**别让它坏（profile 预检）→ 坏了看得见（健康状态）→ 坏了也能用（熔断降级）**。

## 背景

2026-11-12 上午 `~/.dsh/profiles/desktop/node_modules` 被 cordis loader 当成额外插件源，
与 bundle 自带的 tool-fs / tool-fs-search / tool-jobs / tool-skill / tool-goal 撞成重复注册，
报 `tool "read" is already registered`，`session/create` 与 `session/prompt` 全失败。
App 侧 Super Agent 早已是 DSH-first，于是「每发必失败、界面一直转圈」，
而系统里**没有「DSH 不可用」这个状态**，用户看不到任何提示。

## 改动

### 一致性
- `app.js` 勾选框回填 `!== false` → `=== true`（配置缺键时不再显示「已勾选却走本地」）
- `agent_console.load_config` 补严格布尔规范化（字符串 "false" 不再被 `bool()` 判成 True）
- `server.py` self_check 的兜底默认值 `True` → `False`

### 健康可见
- 新增 `_dsh_probe_rpc_detail` / `_dsh_health_snapshot(deep)` / `_dsh_health_decorate`
- `GET /api/dsh/health?deep=0|1`、`POST /api/dsh/restart`、`POST /api/dsh/reset`
- `/api/health` 加 `checks.dsh_web`（只进 warnings，**不进 critical**）
- 前端顶部状态条拼 DSH 状态；面板横幅 `#dsh-health-banner`（重新发现 / 重启 DSH）
- `api()` 支持 `opts.timeout_ms` 覆盖

### 快速失败
- `_dsh_current_web_base(force=False)` 加 30s 黑名单；`_dsh_rediscover` 连续 2 次扫空才设

### 失败编排
- `_dsh_err` / `_dsh_classify_exc`（5 类 code，判据双向）
- `dgtf_memory/dsh_resilience.json` 记 `consecutive_fail` / `circuit` / `events`
- governed 失败一律 **HTTP 200 + code**（绕开 `api()` 对 502 的双发）
- 连续 3 次开熔断 60s；前端三次编排：提示 → 简化模式重试 → 降级卡片 + 切本地
- **永不整体覆盖 `#runlog-body`**（原来会把用户刚发的问题气泡一起清掉）

### 自动拉起
- `_dsh_kick_autostart`（120s 节流；GUI 已在跑时不 kick）
- `_dsh_port_watchdog` 的 `except: pass` 改为记录 `_DSH_WATCH`

### 防复发
- 新增 `dgtf_app/dsh_profile_doctor.py`（inspect / repair）
- 判据 `ok = not node_modules and deps_count == 0`；`node_modules.off` 存在不算风险
- 启动时体检 + `/api/dsh/health` 的 `profile` 字段 + governed **提交前预检**
- `POST /api/dsh/profile/repair` 必须用户手势且 DSH 未运行

## 验证

- 分类器 5 条正例 + 1 条负对照全对
- 连续 3 次失败 → `circuit.open=true`；同 `attempt_id` 不重复计数；成功清零
- 熔断期 governed 返回 `dsh_circuit_open` + HTTP 200，**0.028s**
- `POST /api/dsh/reset` 后立刻提交成功
- 健康快照 `ok=true, state=ok, rpc.ok=true`；`dsh_web` 只进 warnings
- profile 体检 5 条（含两个负对照）；repair 在 DSH 运行时返回 `dsh_running`
- `file_integrity_check` bad=0

## 回滚

环境变量即退：`DGTF_DSH_HEALTH=0` / `DGTF_SA_DSH_FALLBACK=0` / `DGTF_DSH_KICK=0` /
`DGTF_DSH_FASTFAIL=0` / `DGTF_DSH_PROFILE_DOCTOR=0`

## 备注

熔断只影响当次，**绝不回写 config.json、不改勾选框** ——
否则一次抖动会永久关掉 DSH 通道。
