# 底层原理深读：self_kernel

- 文件：dgtf_super_agent/src/self_kernel.py
- 行数：543
- 角色：自我模型：state/journal、能力/限制/目标/技能/健康快照、确定性自指问答

## 关键符号

- def _now()
- def _app_version()
- def _default_state()
- def load_state()
- def _atomic_write(path, data)
- def save_state(data)
- def journal(limit)
- def append_journal(event)
- def _json_rows(path, limit)
- def _goal_snapshot()
- def _skills_snapshot()
- def _memory_snapshot()
- def _has_module(name)
- def capabilities()
- def _body_info()
- def _health()
- def refresh_state()
- def reflect_run(run, verdict, tool_events)
- def answer_query(text)
- def status()
- def pause()
- def resume()
- def stop()

## 调用关系

- _now → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- _app_version → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- _default_state → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- load_state → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- _atomic_write → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- save_state → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- journal → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- append_journal → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- _json_rows → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- _goal_snapshot → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- _skills_snapshot → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- _memory_snapshot → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- _has_module → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- capabilities → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- _body_info → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- _health → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- refresh_state → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- reflect_run → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- answer_query → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- status → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- pause → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- resume → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health
- stop → ValueError, _app_version, _atomic_write, _body_info, _budget_status, _default_state, _deps_status, _goal_snapshot, _has_module, _health

## 状态与 IO

- dgtf_memory"
- 读写信号：Path(、json.dump、json.loads、open(、os.replace、write_text

## 安全/恢复点

- PAUSE
- STOP
- approval
- budget
- gate

## 不变量

- state/journal 原子写
- 能力按真实探测报告
- 自指问答不编造，未知明确说未知

## 深读问题

- 主调用链如何从入口走到状态写入？
- 它读写哪些持久状态？
- 哪些地方做审批/安全/恢复保护？
- 哪些不变量必须一直成立？
- 它失败时如何回滚或留下证据？

## 验证

- py_compile：PASS
- 边界：只读 AST/静态分析；未执行项目业务代码。