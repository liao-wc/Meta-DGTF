# 目标轮 16 · 验收步骤进程树安全终止（防无限挂起）

日期：2026-11-13 16:40（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：16

## 本轮改动（提交 f1797db）

- `scripts/final_acceptance.py`：
  - `run_step()` 由 `subprocess.run(timeout=STEP_TIMEOUT)` 改为
    `run_safe(...)`（Popen+communicate+taskkill /T）：超时会杀掉**整个进程树**
    并返回 `"timeout"`，判 FAIL 而非无限挂起；
  - `_presync()` 的 README/快照同步同样改用 `run_safe`；
  - 保留原有三态语义（SKIP/FAIL/PASS）与证据写入逻辑。
- 至此 `final_acceptance` 的任一步骤即使内部孙进程持有管道，也不会再把验收挂死
  （train_guard 30 分钟挂起事故同类根因）。

## 验证

| 项目 | 结果 |
|---|---|
| run_safe 超时路径 | 3.5s 返回 timeout，无残留（轮 15 实测） |
| `final_acceptance.py` 编译 | 通过 |
| 端到端验收复跑 | 暂未执行：串行锁被四层探针持有中；待探针结束后复跑验证 |
| 四层探针 | CASE route=0 仍在真跑（引擎 16:15:52 起），期 4 case 40-80 分钟 |

## 剩余（下一轮）

1. 探针完成后核验证据（V2.4.1、fail=0）→ 发布门禁预期 PASS 30 / FAIL 1-2。
2. 复跑 `final_acceptance --skip-service` 验证卡死已消除并刷新 acceptance 证据。
3. 事实语料战役与 acceptance 质量子门。
4. 打标签 app-V2.11.x / V2.4.1。
