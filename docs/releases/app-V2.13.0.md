# App V2.13.0 发布说明（2026-11-17）

- App：**2.13.0**
- Super Agent：**V0.12.0**
- 引擎：**V2.4.1（未改；内核已完整移植进 SA）**
- 主题：dgtf_v2 内核完整移植 + kernel_engine 可从 App 入口显式选择

## 一、内核移植

把 `dgtf_engine/dgtf_v2` 完整移植到 `dgtf_super_agent/src/dgtf_v2_port/`：

- **133 个模块**（131 核心 + formal 2）；
- **5 个数据文件**（history_manifest / quality_predictor_model / dual_judge_prior / README / NAMING）；
- **当前引擎快照** `engine/Meta-DGTF-V2.4.1.py`；
- **211 个历史引擎快照**（Meta-DGTF-V2.0.0 … V2.4.0）明确排除（版本产物，不是内核）；
- `scripts/port_dgtf_v2_kernel.py` 可重放；`PORT_MANIFEST.json` 记录每个模块源/目标 sha256。

## 二、11 层接线

- L4 oracle：深度/引擎路径调用移植后的 `DGTFOracle`，写入 `decision.kernel_route`；
- L5 引擎：新增 `kernel_engine` 适配器，显式调用移植的 V2.4.1 引擎快照（分钟级/计费，默认不启用）；
- L6 输出调度：有 `kernel_pack` 时调用移植的 `output_scheduler`，只做补充/兜底，不改写主答案；
- L7 五段审计：有 `kernel_pack` 时调用移植的 `audit_stages`，检查项以 `kernel.*` 合并；
- L10 外部验证：有 `kernel_pack` 时调用移植的 `external_validation`，只记录，不替代人类签署。

App 的 `/api/super_agent/unified/run` 现在透传 `engine / route / rounds / use_kernel_engine / output_mode`；要跑移植内核可显式传：

```json
{"task":"完整研究这个问题","dispatch":true,"engine":"kernel_engine","route":"0,1,both,all"}
```

## 三、验证

| 项 | 结果 |
|---|---|
| 内核根模块导入 | **131 / 131** |
| 移植包编译 | 133 模块 + V2.4.1 引擎快照全部 `py_compile` 通过 |
| 保真比对 | `output_scheduler` / `audit_stages`×4 / `external_validation` / `LAYER_CONTRACTS` / `DGTFOracle` 与原版逐项相等 |
| 内核移植门 | `scripts/test_dgtf_kernel_port.py` **PASS（16 checks）** |
| SA 单测 | **268 / 268 PASS（skipped=1）** |
| App 自测 | **495 / 0 PASS** |
| fast_gate | **34 / 34 PASS** |
| 架构 E2E | **PASS**：run `sa-31a6608be2`（11 层/发布/架构卡/signoff） |
| App 版本一致性 | PASS（2.13.0） |
| file_integrity | 0 bad |

## 四、边界

- 历史 211 个引擎版本快照不复制；当前 V2.4.1 已包含。
- 内核代码完整 ≠ 所有外部服务/密钥就位；crypto/TSA/外部审核模块已移植，真实签署仍取决于服务。
- `kernel_engine` 会真实调用引擎与 API，分钟级且可能计费；日常路径仍走 `backend_chain` / `agent_loop`。
- 原始 `dgtf_engine/dgtf_v2` 保留为 DGTF 生产目录，不删除；SA 不再把它当外部内核依赖。
