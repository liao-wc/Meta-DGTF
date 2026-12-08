# Meta-DGTF App V2.16.610

## 内容

SA 分层能力方案「阶段一：门禁闭环」落地。把门禁从事后检查接到执行环，
让自主任务具备「改完自动验证、失败自动重试」的闭环能力。

### 新增能力

- **动作/门禁映射表** `docs/action_gate_map.json`：9 条路径规则，按变更文件推断该跑哪些门禁。
  `dgtf_app/*.py` → app_selftest + fast_gate；`dgtf_engine/**` → v2_tests + fast_gate；
  `scripts/*.ps1` → ps_syntax；纯 docs/memory → 免门禁；无命中 → fallback 到 fast_gate。
- **`Verifier.infer_gates(changed, root)`**：从 git 变更列表推断门禁，去重保序。
  修掉 `lstrip("./")` 会把 `.workbuddy/` 前缀误剥的 bug（改用精确前缀剥离）。
- **`Verifier.structure_gate_failure()`**：把门禁失败输出压成结构化诊断
  （gate / exit_code / 文件名 / 关键错误行 / hint），供本地模型回灌；
  本地模型对模糊描述容错低，这一步是「零成本重试」能成立的前提。
- **`Verifier.verify_and_retry()`**：推断门禁 → 跑 → 失败回灌 → 重试（≤3 轮）→
  仍失败标红。不传 fix_fn 时只跑一轮，不假装在重试。
- **`scripts/check_ps_syntax.py`**：34 个 ps1/cmd/vbs 的零误报静态契约检查
  （编码、换行、禁用模式、VBS 静默入口参数）。刻意不做括号计数——
  实测会误杀 5 个已被 PowerShell AST 判过的脚本。

### 判据

- `scripts/tests_gate_loop.py`：22 项断言，覆盖映射表结构、8 类路径推断、
  结构化错误、重试链两轮收敛、fix_fn 拒绝即停。零外部依赖、零 LLM、零服务。
- `fast_gate` 新增第 45 项 `gate_loop`；`tests_acceptance_semantics.py` A5f 数量 44→45；
  README 与快照的 fast_gate 数字同步为 45/45。

## 门禁

- `fast_gate` **45 / 45**
