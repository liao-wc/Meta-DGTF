# dgtf_super_agent/src（V0.13.0）

## 目录

- `dgtf_arch/`：11 层架构 + 四层执行核（four_layer）+ 团队/检索/复核/缓存/运行库
- `dgtf_v2_port/`：dgtf_v2 完整移植（133 模块 + V2.4.1 引擎快照）
- `backend_dispatch.py` / `backend_impls.py`：L5 后端舰队
- `autonomous.py` / `executor_port.py`：agent loop 与执行器
- `mission.py` / `task_queue.py` / `proposals.py` / `guard.py` / `sa_eml.py` 等：控制面
- `autonomous_runner.py`：11 层 subprocess 入口

## 已删除（M2）

`v2_mainchain`、`v2_chain_*`、`route_kernel`、`route_memory`、`team`、`team_state`、`synthesis`、`composer`、`service`、`kernel`、`scheduler`、`state`、`contracts`、`executors`、`layer_pools`、`closed_loop`、`orchestration`、`autonomy*`、`dgtf_engine_bridge`、`dgtf_jobs`、`dgtf_tools`、`runtime`、旧 `server/cli/client` 等。

## 快速验证

```bash
python -m unittest discover -s dgtf_super_agent/tests -t dgtf_super_agent
python scripts/test_sa_chat_parity.py
```
