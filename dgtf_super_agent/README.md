# DGTF Super-Agent（V0.16.20）

Super-Agent 子项目；实现已迁入 `dgtf_engine/sa/`。App 统一入口
（`/api/super_agent/unified/run`）经 `dgtf_engine.sa.arch` 调用。

## 当前架构

```text
哲学 → 符号方法 → 交互 → 编排 → oracle → 引擎
→ 输出调度 → 发布前五段审计 → 产物发布 → 发布后验收 → 外部验证
```

- 11 层实现：`dgtf_engine/sa/arch/`（pipeline/engine/oracle/output/audit/publication/acceptance/external/view 等）
- 四层执行核：`dgtf_engine/sa/arch/four_layer.py`
- 内核：`dgtf_engine/sa/v2_port/`（133 模块 + 最新引擎快照；`scripts/sync_kernel_engine_snapshot.py` 同步）
- 旧输入执行链（v2_mainchain / route_kernel / team / closed_loop / 旧 kernel-service 等 36 模块）已在 M2 删除
- **App 总守护**：`dgtf_engine/sa/guard.py` + `scripts/autonomy_daemon.py --guard-only`（健康/重启主责）

## 入口

```bash
python -m dgtf_engine.sa.autonomous_runner --task "检查工作区" --dry-run
python -m dgtf_engine.sa.autonomous_runner --task "解释递归" --engine backend_chain
```

App 内：`POST /api/super_agent/unified/run`（`engine=auto|backend_chain|agent_loop|kernel_engine|team_engine`）。

## 测试

```bash
python -m unittest discover -s dgtf_super_agent/tests -t .
python scripts/test_sa_chat_parity.py
python scripts/test_dgtf_kernel_port.py
```

## 边界

- `kernel_engine` 显式 opt-in；真实引擎分钟级、可能计费。
- 纯对话由 `answer`/`fast_tool` 快路径直答（feedback_rl 不得把 answer 类升级为 native）。
- 旧 run 产物仍可读；旧执行链不再运行。
- `pre-old-chain-delete` tag 可回滚 M2。
