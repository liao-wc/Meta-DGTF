# 目标轮 21 · 探针增量证据修复 + 重跑（上一轮 4h 全量跑中断丢证据）

日期：2026-11-13 20:38（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：21（会话中断后恢复）

## 事故与修复

- **事故**：上一轮全量四层探针（16:08 启动）在会话中断时被终止。脚本只在 4 个 case 全部
  结束后才写证据，因此已完成 3 个 case（route=0 / 0,1 / 0,1,both）的 4 小时真跑全部丢失，
  `_layer_goals_probe_latest.json` 仍是 11-04 的 V2.3.1 旧证据。
- **修复**（`scripts/local_model/probe_layer_goals.py`）：
  - 主循环由列表推导改为逐 case 执行；
  - **每个 case 完成后立即写 `_layer_goals_probe_latest_partial.json`**（含 cases_done、
    engine_version、wall_sec），会话中断/超时不再丢已完成进度；
  - 仅当全部 case 全绿（无 FAIL/无 NOT_RUN）才覆盖正式 latest（原有保护不变）。

## 验证

- 探针已按新代码重启：PID 3832，`--rounds 2 --timeout 1800`，日志 runs/_probe_full3.log；
  预检（E1-E4）已完成并进入首个 case。
- 本轮恢复目标（revision 3，activation=armed）。
- 发布门禁维持 PASS 28 / FAIL 3（探针证据待刷新）。

## 剩余（下一轮）

1. 探针跑完后用 `check_probe_evidence.py` 核验（期望 engine=V2.4.1、fail=0）→
   `sync_readme_numbers.py --write` → 复跑发布门禁（预期 PASS 30 / FAIL 1-2）。
2. 复跑 `final_acceptance --skip-service`（进程树安全终止后的完整验证）。
3. 事实语料战役 + acceptance 质量子门。
4. 打标签 app-V2.11.x / V2.4.1。
