# B · 迁移与回滚

- 日期：2026-12-14
- 原则：**默认不启用、可一键回退、不动数据、失败留痕**
- 参照：仓库已有的开关范式——`DGTF_SA_ARCH=0`（`README.md:134`）、`DGTF_LAYER_REENTRY=0`（`layer_state_machine.py:110-113`）

## 1. 分阶段迁移

| 阶段 | 触发 | 行为 | 产物流向 | 回退 |
|---|---|---|---|---|
| P0 | 无（本任务） | 只有原型包与判据，生产完全不受影响 | 无 | 删除 `packages/dgtf_runtime/` |
| P1 | 手动运行影子脚本 | 读 `outputs/*.packed.json`，用 `validate_stage` 复判，与 `contracts.validate_result` 比对 | 只写 `docs/plans/.../B_shadow_replay.json` | 不运行即无影响 |
| P2 | `DGTF_RUNTIME=1` | 引擎在四层契约组装处改调 runtime 钩子（同进程） | 仍写原 `packed`，只多一个 `runtime` 段落 | `DGTF_RUNTIME=0` |
| P3 | 独立包发布 | App/引擎通过适配器消费外部 `dgtf_runtime` | 同 P2 | 回退到 P2 的内置路径 |

**默认值**：P2 起 `DGTF_RUNTIME` 未设置 = `0`（旧链路）。这与仓库现有“opt-in”风格一致。

## 2. 开关语义

| 变量 | 取值 | 含义 |
|---|---|---|
| `DGTF_RUNTIME` | `0`（默认）/ `1` | 0=引擎内联旧路径；1=走 runtime 钩子 |
| `DGTF_RUNTIME_STRICT` | `0`（默认）/ `1` | 1=契约不满足直接失败；0=记录 `runtime_contract_warn` 后继续旧路径 |
| `DGTF_RUNTIME_SHADOW` | `0`（默认）/ `1` | 1=只复判不替换（P1 用） |

解析位置建议：与 `layer_state_machine.py:111` 同样的 `os.environ.get(...).strip().lower() not in ("0","off","false","no")`，避免 `"False"` 被当成真。

## 3. 兼容性验收

| 检查 | 命令 | 通过线 |
|---|---|---|
| 原型判据 | `python -m pytest packages/dgtf_runtime/tests -q` | 12 passed（当前已达成） |
| 契约等价（P1） | `python scripts/shadow_runtime_contract.py --limit 20` | 同一 packed 两端 accept/reject 一致率 100% |
| 引擎回归（P2） | `python fast_gate.py` + `python scripts/run_v2_tests.py` | 与原基线同绿（61/61、79/79） |
| 产物差异（P2） | 同一问题 `DGTF_RUNTIME=0/1` 各跑一次 | `packed` 除新增 `runtime` 段外无差异 |
| 回退（P2） | 设 `DGTF_RUNTIME=0` 重跑 | 与迁移前逐字节一致的 `packed`（时间戳除外） |

## 4. 失败留痕

- 每个阶段失败写 `runtime_contract_warn` / `runtime_error` 到 `packed.runtime.errors`，**不删已有行**。
- `DGTF_RUNTIME_STRICT=0` 时：记录 warn，回退旧路径，答案不受影响。
- `DGTF_RUNTIME_STRICT=1` 时：该层判失败，走引擎原有重试/降档逻辑。
- 三条红线不因开关改变：
  1. 记忆只影响调度/阈值（`memory.py:302`）；
  2. EML/调度不碰答案文本；
  3. `all` 不重写前层。

## 5. 数据与版本

- **无数据迁移**：runtime 不写 `outputs/`、`dgtf_memory/`；不存在 schema 升级。
- **无版本绑定**：`dgtf_runtime` 用独立 `__version__`（0.1.0），与引擎 `2.4.6` 解耦；P2 只在 `packed.runtime.schema` 记录 `dgtf.runtime.v1`。
- **无新增依赖**：P0 零依赖；P2 只 import 同仓库纯模块。

## 6. 回滚剧本（P2 上线后出事）

```text
1. 设 DGTF_RUNTIME=0（无需改代码、无需重启本地模型）
2. 重跑同一问题，确认 packed 与迁移前一致
3. 保留 packed.runtime 段落作为故障证据（不删）
4. 定位：契约判据差异 / 钩子实现差异 / 调度信号差异
5. 修复后先开 DGTF_RUNTIME_SHADOW=1 复判，再开 =1
```

## 7. 迁移的“不做”

- 不把引擎单文件拆成多文件（P3 之前）；
- 不移动 `dgtf_engine/dgtf_v2/*` 任何现有文件；
- 不修改 `contracts.py` 的对外语义（只允许新增字段/函数）；
- 不让 runtime 依赖本地模型或 8772/8773 服务。
