# DGTF Super-Agent（V0.14.0）

独立 Super-Agent 子项目；App 统一入口（`/api/super_agent/unified/run`）通过 `dgtf_super_agent.src.dgtf_arch` 调用。

## 当前架构

App 2.15.0 / SA V0.14.0 起：

```text
哲学 → 符号方法 → 交互 → 编排 → oracle → 引擎
→ 输出调度 → 发布前五段审计 → 产物发布 → 发布后验收 → 外部验证
```

- 11 层实现：`src/dgtf_arch/`（pipeline/engine/oracle/output/audit/publication/acceptance/external/view 等）
- 四层执行核：`src/dgtf_arch/four_layer.py`（旧 team/team_state 的四层子集）
- 内核：`src/dgtf_v2_port/`（133 模块 + V2.4.1 引擎快照；`scripts/port_dgtf_v2_kernel.py` 可重放）
- 旧输入执行链（v2_mainchain / route_kernel / team / closed_loop / 旧 kernel-service 等 36 模块）已在 M2 删除
- **App 总守护**：`src/autonomy/guard.py` + `scripts/autonomy_daemon.py --guard-only`（健康/重启主责，详见 [docs/autonomy_chief_guardian.md](docs/autonomy_chief_guardian.md)）

## 入口

```bash
python -m dgtf_super_agent.src.autonomous_runner --task "检查工作区" --dry-run
python -m dgtf_super_agent.src.autonomous_runner --task "解释递归" --engine backend_chain
```

App 内：`POST /api/super_agent/unified/run`（`engine=auto|backend_chain|agent_loop|kernel_engine|team_engine`）。

## 测试

```bash
python -m unittest discover -s dgtf_super_agent/tests -t dgtf_super_agent
python scripts/test_sa_chat_parity.py
python scripts/test_dgtf_kernel_port.py
```

## 边界

- `kernel_engine` 显式 opt-in；真实引擎分钟级、可能计费。
- 纯对话由 `backend_chain` 直答；工具/任务可走 `agent_loop`。
- 旧 run 产物仍可读；旧执行链不再运行。
- `pre-old-chain-delete` tag 可回滚 M2。
