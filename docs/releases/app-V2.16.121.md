# App V2.16.121（2026-11-24）

## GATE ENV FIX · 门禁解释器自选 + 提案合并 + 发版前置校验

### 门禁：解释器自选（本轮主因修复）
- 新增 `scripts/_child_python.py`：解释器解析唯一真相源。`pick_python()` 给证据，
  `child_python()` 给门禁用；**排除 py launcher**（它执行带 shebang 的脚本时会按
  shebang 去 PATH 找解释器，导致「`py -c "import yaml"` 通过、`py script.py` 缺 yaml」），
  探测改用脚本形态而非 `-c`。
- `fast_gate.py`：42 处裸 `sys.executable` → `child_py()`（懒加载缓存）；探针内保留
  1 处兜底，改读 `DGTF_GATE_PY`。
- `scripts/app_startup_budget_check.py`：自选能 import yaml 的解释器；子进程 stderr
  落临时文件（原来丢 DEVNULL，崩溃看不见死因）；轮询加 `p.poll()` 早退；证据新增
  `interpreter` / `attempt_detail` 字段；找不到合格解释器时 `skipped:true`，不判红也不冒充通过。
- 效果：**18 分 13 秒 / PASS 35-FAIL 6 → 44.6 秒 / 41-0**，managed python 与系统 python 同口径。

### 判据加固
- `scripts/tests_acceptance_semantics.py` 新增 F0–F8（45→54 项）：钉住「门禁子进程
  必须用能跑项目的解释器」，含变异体（把 `child_py()` 换回裸解释器后 F3/F5 必须不成立）。
- `scripts/sync_readme_numbers.py`：`pat4` 原正则只认 `fast_gate **N/M**`，而 README
  实际是 `fast_gate **N / M PASS**` ⇒ 该段校验从未匹配过任何一行（死代码），
  README 顶部 39/39 与表格 41/41 长期矛盾而门禁全绿。修后加 `\s*` 与可选 `PASS`，
  变异体（改回 39）必红。
- `scripts/app_version_check.py`：发版阻断 —— README 实测数字必须与证据一致，
  否则版本号对齐也会把旧数字带进发布说明。

### 提案噪声治理
- `_auto_proposal`：安全拦截（`security_blocked_tool_access`）按日合并为一条审计记录，
  累加 `blocked_count`、刷新最新任务，重复项移入 `_merged/security-blocked-<日期>/` 留痕，
  避免上百条 expired 空提案淹没真提案。
- `scripts/app_release.py`：默认「版本同步」条目同日同标题合并为一条（保留最新版本），
  自定义主题条目不做合并，保持审计粒度。

### 运行时
- `_run_dsh_agent_raw`：启动前把 `TEMP/TMP/TMPDIR` 指到工作区外，避免 DSH 沙箱拒绝
  工作区内临时路径导致自审空转；找不到工作区外可写临时目录时**不硬启动**，直接返回
  明确错误。

### 诊断
- `scripts/audit_quality_kpi.py`：表达契约缺失项细分 + 抽样，用于人工复核修复提示
  是否只产出套话。
- `scripts/quick_round_gate.py`：质量 KPI 只告警不阻断（`QUALITY_READY_MIN=15.0`、
  `QUALITY_CONTRACT_MISSING_MAX=40`），阈值用于提示口径漂移。
- `scripts/test_budget_stop_contract.py`：补两档预算对照（45k 线上回放档 / 90k 长任务档）
  与 `effective_stop` / `answer_reserve` 口径注释。

### 门禁状态
- fast_gate 41/41 PASS（系统 python 与 managed python 均通过，约 45s）
- App 冷启动 2.68–6.99s / 10s 预算
- tests_acceptance_semantics 54/0
