# 目标轮 8 · 保真门禁发布类测试修复

日期：2026-11-13 15:42（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：8

## 本轮修复（三个硬编码过期测试）

保真门禁上一轮有 18 项失败，其中 3 项是发布工具链里的**历史版本硬编码测试**：

1. `scripts/test_release_docs_consistency.py`：断言 `app_version_latest.version == "2.4.1"`
   且缓存标签以 `2.4.1-` 开头（当前 App 已到 2.11.x）。改为从 `dgtf_app/server.py` 读
   `APP_VERSION` 动态校验：版本记录/发布说明/CHANGELOG/NAMING/缓存标签一致。
2. `scripts/test_release_2_4_1.py`：断言 `"2.4.1" in dgtf_app/server.py`（App 已改为
   find_engine 动态选最高版，不再硬编码引擎版本）。改为「最高版引擎 == 发布 JSON 版本、
   打包元数据完整、App 走动态引擎目录」的实质一致性检查。
3. `scripts/test_app_version_ack.py`：断言 `btn.title not in app.js`（旧实现细节，
   现多个无关按钮合法使用 btn.title）。改为验证 ack 机制本身（build_stamp /
   dgtf_version_ack / waitForAppRestart / data-build / localStorage 比较等）。

三个测试同时把历史遗留的硬编码 `TOTAL 0 FAIL ...` 输出改为真实计数与退出码。

## 验证

| 项目 | 结果 |
|---|---|
| test_release_docs_consistency | **8/8 PASS** |
| test_release_2_4_1 | **10/10 PASS** |
| test_app_version_ack | **9/9 PASS** |
| 保真门禁复跑 | pass **382**、fail **13**（上一轮 377/18），ok=false；证据已刷新 |
| 发布门禁 --pre-tag | **PASS 28 / FAIL 4 / N/A 3** |
| 剩余 FAIL | acceptance 未全绿 + 时序；fidelity ok=false（13 项）；probe V2.3.1 |

## 保真门禁剩余 13 项

intent_fidelity、intent_holdout、standalone_synthesize_cli、external_validation_app、
gsm8k_slice、coverage_matrix、external_benchmark_latest、browser_e2e_gate、
engine_locked_budget、readout_catalog、big_spiral_real、readout_repair、soul_acceptance。

其中 `browser_e2e_gate` 在 App 健康时会真跑 headless 浏览器检查（需浏览器栈），
本机当前失败；其余属模型能力/证据面。

## 剩余（下一轮）

1. 继续修保真门禁：browser_e2e_gate（浏览器栈/证据）与 engine_locked_budget、readout_* 等工具链项。
2. acceptance 质量子门（replay_guard/process_gate）数据战役。
3. probe 按 V2.4.1 重跑（并行会话 fresh-playbook 进行中）。
4. 发布门禁冲 PASS 30+；打标签 app-V2.11.113 / V2.4.1。
