# DGTF V2 内核完整移植报告（2026-11-17）

- 目标：把 `dgtf_engine/dgtf_v2` 内核完整移植进 Super Agent，不再把引擎包当外部依赖。
- 版本：Super Agent V0.12.0 · App 2.12.0 · 引擎快照 V2.4.1
- 结论：**133 个模块 + 5 个数据文件 + 当前引擎快照已移植；关键函数与原版逐项保真。**

## 一、移植范围

| 内容 | 数量 | 说明 |
|---|---:|---|
| 核心模块 | 131 | `dgtf_engine/dgtf_v2/*.py`，排除 `tests*.py` |
| formal 子包 | 2 | `formal/__init__.py` + `formal/dgtf_core.py` |
| 数据文件 | 5 | `history_manifest.json` / `quality_predictor_model.json` / `dual_judge_prior.json` / README / NAMING |
| 当前引擎 | 1 | `engine/Meta-DGTF-V2.4.1.py` |
| 历史引擎快照 | 211 | `Meta-DGTF-V2.0.0 … V2.4.0` 明确排除（版本产物，不是内核） |

目标目录：`dgtf_super_agent/src/dgtf_v2_port/`

## 二、移植方法（可重放）

脚本：`scripts/port_dgtf_v2_kernel.py`

1. 复制所有非测试 Python 模块与 formal 子包；
2. 把绝对 `dgtf_v2` 导入重写为 `dgtf_super_agent.src.dgtf_v2_port`；
3. 引擎文件内 `_V2_PROJECT_ROOT/_V2_CORE_ROOT` 与 `dual_judge_prior.json` 路径按移植后位置改写；
4. `provenance.py` 的引擎目录改为移植后目录；
5. 生成 `PORT_MANIFEST.json`（每个模块源/目标 sha256）与 `port_info.py`；
6. 字节写入保留原 CRLF，避免 Windows 下 `\r\r\n`。

```bash
python scripts/port_dgtf_v2_kernel.py          # 生成/更新移植
python scripts/port_dgtf_v2_kernel.py --check  # 只校验文件存在
```

## 三、11 层如何用移植内核

门面：`dgtf_super_agent/src/dgtf_arch/kernel.py`

| 层 | 用法 |
|---|---|
| L4 oracle | 深度/引擎路径调用 `kernel.oracle_route()`（移植后的 `DGTFOracle`），结果写入 `decision.kernel_route` |
| L5 引擎 | 新增 `kernel_engine` 适配器：显式选择时子进程运行移植的 `Meta-DGTF-V2.4.1.py`，读取 packed 产物 |
| L6 输出调度 | 有 `kernel_pack` 时调用 `kernel.output_schedule()`（移植后的 `output_scheduler`），只做补充/兜底，不改写主答案 |
| L7 五段审计 | 有 `kernel_pack` 时调用 `kernel.audit_pack()`（移植后的 `audit_stages`），检查项以 `kernel.*` 合并 |
| L10 外部验证 | 有 `kernel_pack` 时调用 `kernel.external_validate()`（移植后的 `external_validation`），只记录，不替代人类签署 |

`kernel_engine` 是显式 opt-in：`ctx.engine="kernel_engine"` 或 `prefer_backend="kernel"`；日常对话/任务仍走 `backend_chain` / `agent_loop`。

## 四、验证

| 项 | 结果 |
|---|---|
| 内核模块导入 | **131 / 131** 根模块全部导入成功 |
| 移植包编译 | 133 模块 + 引擎快照全部 `py_compile` 通过 |
| 保真比对 | `output_scheduler` / 4 个 `audit_stages` / `external_validation` / `LAYER_CONTRACTS` / `DGTFOracle` 与原版逐项相等 |
| 内核移植门 | `scripts/test_dgtf_kernel_port.py` **PASS（16 checks；含引擎模块导入）** |
| fast_gate | **34 / 34 PASS** |
| SA 单测 | **268 / 268 PASS（skipped=1）**（含 kernel 集成 4 项） |
| 架构 E2E | **PASS**：run `sa-13db84a2ed`（11 层 / 发布 / 架构卡 / signoff） |

## 五、边界

1. **不复制历史引擎版本**：211 个 `Meta-DGTF-V2.x.x.py` 是版本快照，复制会让 SA 体积/维护成本爆炸；当前 V2.4.1 已完整包含。
2. **内核代码完整 ≠ 所有外部服务可用**：crypto/TSA/AI 审核等模块已移植，但真实签署/外部验证仍取决于服务/密钥。
3. **kernel_engine 是真实引擎调用**：分钟级、可能计费；默认不启用。
4. **保真比对覆盖关键确定性函数**，不是 133 模块的逐行等价证明；但所有模块可导入/编译，manifest 记录源/目标哈希，后续可用脚本重放。
5. 原始 `dgtf_engine/dgtf_v2` 保留为生产引擎目录，不删除；SA 不再依赖它（除 App 原有引擎适配器外）。
