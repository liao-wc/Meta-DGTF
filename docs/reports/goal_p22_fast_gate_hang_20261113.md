# 目标轮 22 · fast_gate/pre-commit 15 分钟挂起修复（全绿 32/0）

日期：2026-11-13 20:50（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：22

## 根因与修复

1. **pre-commit/fast_gate 挂起 15 分钟的根因**：
   `fast_gate` 的 `acceptance_semantics` 检查会跑 `tests_acceptance_semantics.py`；
   该测试导入 `final_acceptance`，而 `final_acceptance` 在 import 时就
   `acquire_serial_lock("local_chain")`（默认 timeout=900s）——当探针/引擎长跑持有
   串行锁时，语义测试在锁上等 900s，把 pre-commit 钩子挂死 15 分钟。
2. **修复**：
   - `scripts/final_acceptance.py`：支持 `DGTF_ACCEPTANCE_SKIP_LOCK=1` 跳过串行锁
     （语义测试用；真实验收仍走锁）。
   - `scripts/tests_acceptance_semantics.py`：入口即设该环境变量（本测试只做构造性断言，
     不跑真实引擎步骤）。
   - `fast_gate.py`：并行检查由 `subprocess.run(timeout=900)` 改为
     `scripts/_subproc_safe.run_safe`（超时杀整棵进程树，避免孙进程持管道二次阻塞）。

## 验证

| 项目 | 结果 |
|---|---|
| 语义测试（跳锁后） | **PASS 45 / FAIL 0，32s**（此前挂 900s） |
| fast_gate 全量 | **PASS 32 / FAIL 0**（exit 0，约 1 分钟内完成） |
| README/快照数字同步 | 已 `--write`，fast_gate 表格 32/32 对齐 |
| 文件完整性证据 | 已刷新（ok=true） |
| 四层探针 | PID 3832 全量真跑中（增量证据版），case 0 进行中 |

## 剩余（下一轮）

1. 探针跑完 → `check_probe_evidence.py` 核验（期望 V2.4.1、fail=0）→
   sync → 复跑发布门禁（预期 PASS 30 / FAIL 1-2）。
2. 复跑 `final_acceptance --skip-service`（进程树安全终止 + 跳锁修复后的首次完整验证）。
3. 事实语料战役 + acceptance 质量子门。
4. 打标签 app-V2.11.x / V2.4.1。
