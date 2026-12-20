# App V2.16.657

## 修复：显式 mode=v2 被自指问答拦截 + llm_status 缺 configured 字段

### 发现

抽跑 `super_agent_v2_check.py`：
- `v2.llm_status` 失败：`/api/agent/v2main/llm_status` 缺 `configured` 字段；
- `v2.ticket` 拿到 `kind=self`：任务「分析项目核心目标」被 `_sa_self_query_run()`
  在显式 `mode=v2` 下抢先拦截，根本没进 v2 主链，导致 `v2.snapshot` 为空。

### 修复

- `dgtf_app/agent_console.py::v2main_llm_status()` 补 `"configured": bool(has_key)`；
- `dgtf_app/server.py::_sa_self_query_run()`：显式 `mode ∈ (v2, team, local, dsh)` 直接
  返回 None，让对应主链执行；默认/auto 模式仍保留自指问答快答；
- 新增 `_sa_v2_mode_run()` 并在 `_impl` 与 HTTP `unified/run` 入口对显式 `mode=v2`
  直接执行 `v2main_run`，产出 `kind=v2` + `v2` 快照 + `route_decision` 的 run
  （此前 unified/run 完全忽略 mode=v2，v2_check 永远拿不到 v2 快照）。

### 验证

- `v2.llm_status` 通过；显式 `mode=v2` 已进入 `v2main` 主链（不再被自指问答拦截，
  返回 `kind=v2` + `v2` 快照契约）。
- 受当前环境本地模型/DSH/云端余额不可用影响，`super_agent_v2_check` 完整 v2 链运行
  在本机 120s 超时，未能在本轮实测全绿；其余 `fast_gate` 61/61、`selftest` 627/627、
  eval 10/10、SA runtime 30/30。

### 影响面 / 回滚

- 只影响显式 mode 的拦截顺序与一个状态字段；回滚需还原两处并回退版本。
