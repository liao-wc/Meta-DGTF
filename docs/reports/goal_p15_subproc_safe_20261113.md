# 目标轮 15 · 验收卡死修复：子进程树终止 + train_guard UTF-8

日期：2026-11-13 16:32（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：15

## 修复

1. **新增 `scripts/_subproc_safe.py`**（可入库的通用助手）：
   - `run_safe(args, timeout=...) = Popen + communicate(timeout)`；
   - 超时用 `taskkill /F /T` 终止**整个进程树**，再短超时回收管道；
   - 返回 `"timeout"` 作为 returncode，调用方可判 FAIL/SKIP，绝不无限阻塞。
2. **`scripts/local_model/test_train_guard.py`**：
   - 改用 `run_safe`（此前 subprocess.run 超时后孙进程持管道 → 实测挂 30 分钟）；
   - 入口 stdout/stderr 切 UTF-8（此前打印含 ⇒ 的断言信息触发 GBK UnicodeEncodeError）。
3. 说明：原放在 `scripts/local_model/_subproc_safe.py` 因该目录 `_*.py` 被 gitignore，
   已迁到 `scripts/_subproc_safe.py`（可入库），并同步导入路径。

## 验证

| 项目 | 结果 |
|---|---|
| run_safe 超时路径（sleep 30 / timeout 3） | **3.5s 返回 RC=timeout**，无残留 |
| train_guard 修复后 | **PASS 2 / FAIL 0**（exit 0，此前挂 30 分钟+ 后 GBK 崩溃） |
| 对验收的影响 | final_acceptance 的已知卡死步骤消除，验收可完整执行（下一轮复跑验证） |

## 探针状态

四层探针（PID 22208）CASE route=0 仍在真跑（引擎子进程 16:15:52 起），
串行锁由探针持有；其余 engine 任务会等待。预计 4 case 40-80 分钟。

## 剩余（下一轮）

1. 核验四层 probe 证据（V2.4.1、fail=0）→ 发布门禁预期 PASS 30 / FAIL 1-2。
2. 复跑 final_acceptance 验证卡死已消除（会刷新 acceptance 证据）。
3. 事实语料战役 + acceptance 质量子门。
4. 打标签 app-V2.11.x / V2.4.1。
