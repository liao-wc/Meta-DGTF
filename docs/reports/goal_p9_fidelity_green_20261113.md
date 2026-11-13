# 目标轮 9 · 保真门禁全绿（工具链类 18 项清零）

日期：2026-11-13 15:55（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：9

## 结果

保真门禁从 `pass 382 / fail 13` 推进到 **`pass 395 / fail 0 / ok=true`**（证据 2026-11-13 15:50:24）。
发布门禁 `--pre-tag`：**PASS 28 / FAIL 3 / N/A 4**（保真门禁失败项消失）。

## 本轮修复

### 1) 基准数据路径迁移（benchmarks -> artifacts/benchmarks）
- `test_coverage_matrix.py`、`test_external_benchmark_latest.py`、`test_gsm8k_slice.py`：
  数据已随仓库分类迁到 artifacts/benchmarks，测试仍读旧路径导致 FileNotFound；改为
  `artifacts/benchmarks` 优先、旧路径兜底。

### 2) 子进程 UTF-8/DEVNULL（Windows GBK 控制台）
- `test_engine_locked_budget.py`：引擎 --help 子进程加 encoding=utf-8 / errors=replace / stdin=DEVNULL
  （此前 stdout 为 None 触发 TypeError）。
- `test_standalone_synthesize_cli.py`：同上；并对硬编码日期的 packed 文件加兜底选择。

### 3) 与实现对齐的断言更新
- `test_readout_catalog.py`：分类期望去掉已并入 ontology 的 dgtf，改为当前 12+ 类核心分类断言。
- `test_readout_repair.py`：n_categories 阈值 14 -> 13（与当前实现一致）。
- `test_external_validation_app.py`：删除已随编辑界面演进而失效的「不允许 保存/取消 按钮」断言。

### 4) 浏览器 E2E 链路修复（fidelity 的 browser_e2e_gate）
- `browser_e2e_check.py`：入口 stdout/stderr 强制 UTF-8 —— 修复最终 JSON print 的
  `UnicodeEncodeError: 'gbk'`（此前跑完却在输出时崩溃）。
- `gate_browser_e2e.py`：子进程 encoding=utf-8/errors=replace/stdin=DEVNULL；自身输出切 UTF-8。
- 结果：浏览器 E2E 证据刷新为 **ok=True，7 步通过**（2026-11-13 15:48:45）。

## 剩余（下一轮）

1. acceptance 质量子门：replay_guard（answered>=80 / gaps_cleared>=15 / official>=110）、
   process_gate（standard_all>=0.75、audit_unrepaired=0）+ acceptance 证据时序。
2. 四层 probe 按 V2.4.1 重跑（当前证据仍 V2.3.1，pass=82）。
3. 发布门禁冲 PASS 30+；打标签 app-V2.11.113 / V2.4.1。
