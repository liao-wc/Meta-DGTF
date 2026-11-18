# L5 适配器收敛（2026-11-18）

## 变更

按用户要求，engine_mod 的 L5 适配器从 6 个收敛为 3 个：

- dgtf_native
- kernel_engine
- dry

### backend_chain / agent_loop：并入 dgtf_native

旧实现移动到 engine.py 内部函数：

- _run_backend_chain(registry, exec_plan, ctx, emit)
- _run_agent_loop(registry, exec_plan, ctx, emit)

DGTFNativeEngine(registry, intent=...) 按 intent 分派：

| intent | 执行面 | lane |
|---|---|---|
| native | LayerScheduler + JumpStack + 四层契约 + EML | 真实四层 |
| backend_chain | backend_dispatch 调度链 | lane 1 + 确定性 all |
| agent_loop | RemoteExecutor 四层工具循环 | 真实 0/1/both/all |

### dgtf_engine：移除，归一到 kernel_engine

旧 dgtf_engine 意图现在由 KernelEngine 承接，调用 SA 内移植的
V2.4.1 引擎快照；不再保留独立适配器。

### 对外兼容

旧名字保留为 route intent，不再对应适配器类：

- backend_chain -> DGTFNativeEngine(intent=backend_chain)
- agent_loop -> DGTFNativeEngine(intent=agent_loop)
- dgtf_engine -> KernelEngine

engine.py 注册表只有：

- dgtf_native -> DGTFNativeEngine
- kernel_engine -> KernelEngine
- dry -> DryEngine

## 代码

- engine.py
- contracts.py：新增 ADAPTER_NAMES；旧名字保留为 ENGINE_NAMES 里的 intent
- view.py：架构视图 engines 只列 3 个适配器
- pipeline.py：用 meta.engine_intent 判定 chat/agent_loop/native，不再依赖结果 name
- audit.py：四层/kernel 审计按 intent
- super_agent_architecture.md：架构图与第 7 节同步

## 迁移表

| 旧适配器 | 新位置 | 结果 name | 审计 intent |
|---|---|---|---|
| backend_chain | DGTFNativeEngine(intent=backend_chain) | dgtf_native | backend_chain |
| agent_loop | DGTFNativeEngine(intent=agent_loop) | dgtf_native | agent_loop |
| dgtf_engine | KernelEngine | kernel_engine | dgtf_engine |
| kernel_engine | KernelEngine | kernel_engine | kernel_engine |
| dgtf_native | DGTFNativeEngine(intent=native) | dgtf_native | dgtf_native |
| dry | DryEngine | dry | dry |

## 验证

- 全量 SA 单测：327/327 PASS（skipped=1；新增适配器路由测试后 329）
- fast_gate：PASS 37 / FAIL 0
- perf_sa_gate：PASS 6 / 6
- 适配器类扫描：engine.py 仅 KernelEngine、DGTFNativeEngine、DryEngine
- 旧 intent 路由测试：backend_chain -> dgtf_native；dgtf_engine -> kernel_engine

## 边界

- oracle/coordination 仍可能输出旧名字，这是 route intent，不是适配器；
  执行入口统一归一到 3 个适配器。
- dgtf_engine 的旧行为（外部 registry engine 端口）不再直接保留；如果某个
  部署显式依赖外部引擎端口，需要改用 kernel_engine 或重新接入。
