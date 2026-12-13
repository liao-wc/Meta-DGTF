# B · 汇总

- 日期：2026-12-14
- 状态：完成（设计 + 可运行原型；未接入生产）

## 1. 产出

### 文档（本目录）

| 文件 | 内容 |
|---|---|
| `B_runtime_package_plan.md` | 耦合现状、目标/非目标、目录树、模块对应、P0–P3 路线、风险 |
| `B_api_contract.md` | `run()` 输入输出、四个钩子契约、适配器契约、V2 边界、版本兼容 |
| `B_dependency_boundary.md` | 允许/禁止清单、AST 判据、包体预算、破坏症状 |
| `B_migration_rollback.md` | P0–P3 迁移、开关语义、兼容验收、失败留痕、回滚剧本 |
| `B_minimal_example_plan.md` | 最小示例、12 项 mock 判据、接真实 LLM 的方式、成本控制 |
| `B_summary.md` | 本文件 |

### 原型（`packages/dgtf_runtime/`）

| 文件 | 行数 | 作用 |
|---|---:|---|
| `runtime.py` | 241 | 循环 / 契约校验 / 回滚 / usage / trace |
| `hooks.py` | 30 | 钩子协议 + HookContext |
| `__init__.py` | 23 | 导出 |
| `adapters/openai_compat.py` | 80 | 标准库 OpenAI 兼容适配器（可选） |
| `examples/minimal.py` | 61 | 离线可跑的 0→1→both→all |
| `tests/test_runtime.py` | 150 | 13 项判据 |
| 合计 | **≈620 行** | 对比引擎 36,560 行 |

## 2. 验证结果

```text
$ python -m pytest packages/dgtf_runtime/tests -q
13 passed in 0.28s

$ python packages/dgtf_runtime/examples/minimal.py
exit code 0（ok=true, calls=4, trace 四个 done）

$ python scripts/shadow_runtime_contract.py --limit 30
PASS: fixtures + packed 单向蕴含一致
（9 夹具 + 31 个 packed stage 用例；contracts 接受 ⇒ runtime 接受）
```

已覆盖：四层顺序、空 aspects 拒绝、decidable 无 citation 拒绝、all 缺 not_do 拒绝、score 越界拒绝、回滚后重试幂等、重试耗尽无半成品、route 子集、预算超限、依赖边界 AST、公开校验函数、密钥脱敏。

## 3. 关键结论

1. **可拆**：契约层（`contracts.py`、`layers_*.py`）本来就是纯逻辑，拆包不需要搬 1.87 MB 引擎。
2. **边界清楚**：重依赖集中在单文件引擎顶部（`openai`/`dotenv`/`yaml`/`jieba`）与产品层；runtime 用 AST 判据把它们挡在门外。
3. **契约同口径**：原型的 `validate_stage` 与 `contracts.py` 的 F2–F5 判定一致（0 层空 aspects、1 层 citation、all 层四件套）。
4. **回滚是层级而非 token 级**：与 A 的结论一致，`...` 当前只能是“回到本步快照 / 跨跑续跑”。
5. **政策依据存在**：`README.md:371` 明确“仅允许独立的 engine-only 仓库”，本方案是它的技术前置。
6. **P1 已落地**：`scripts/shadow_runtime_contract.py` 用 9 个夹具 + 31 个 packed stage 用例
   验证了“生产契约接受 ⇒ runtime 接受”的单向蕴含，0 违例。

## 4. 待决策项

| 编号 | 事项 | 选项 | 建议 |
|---|---|---|---|
| BD1 | `packages/` 顶层目录是否保留 | (a) 保留为长期目录；(b) 改为 `dgtf_engine/dgtf_runtime/`；(c) 只留 `examples/` | (a) 保留：语义上就是“可独立发布物” |
| BD2 | `tension.score` 是否进 F4 正式契约 | (a) 只作 runtime 字段；(b) 进 `layers_both` 与 packed | (b) 但要等 D 的阈值方案定稿 |
| BD3 | 是否在 P2 前发布 engine-only 子仓库 | (a) 先内部 P1/P2；(b) 直接拆仓库 | (a) 先影子回放，避免“公开了但不对” |
| BD4 | `DGTF_RUNTIME` 默认值 | (a) 默认 0（旧链路）；(b) 默认 1 | (a) 必须；未验证前不切默认 |

## 5. 建议下一步

1. **P1 影子回放（已落地）**：`scripts/shadow_runtime_contract.py` 已跑通；后续可把 glob 指向
   `outputs/**/*.packed.json` 做更大样本。
2. **等 D 定稿**：`tension.score` 的归一化/阈值确定后，再决定是否进 F4。
3. **向 owner 汇报 BD1/BD3**：尤其“是否保留 `packages/`”会影响仓库分类与 `release_process_check`。
4. **不改 README**：B 未接生产前，README 不写“已拆包”；只在本目录留设计。

## 6. 边界声明

- 未修改引擎、App、Super Agent、README、LICENSE、任何门禁脚本。
- 原型不联网、不读 `.env`、不写 `outputs/`/`dgtf_memory/`。
- 12 项判据为 mock，不产生 API 成本。
- `packages/dgtf_runtime/` 是新增目录，未接入任何生产入口。
