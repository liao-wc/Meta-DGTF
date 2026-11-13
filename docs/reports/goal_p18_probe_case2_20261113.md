# 目标轮 18 · 探针 case2 完成、case3 进行中 + 证据体检脚本

日期：2026-11-13 16:55（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：18

## 探针进展（PID 22208）

- CASE route=0（0 层）已完成：651.5s，provenance=V2.4.1，P1-P7 检查 PASS。
- CASE route=0,1（0+1 层）已完成，进入 CASE route=0,1,both（目标层 both）真跑，
  当前引擎子进程执行中。
- 证据文件仍在 4 case 全部结束后一次性写出（`outputs/_e2e_local/_layer_goals_probe_latest.json`）。

## 新增工具（提交 dfec6d0）

`scripts/check_probe_evidence.py`：四层 probe 证据体检（只读、零 GPU）
- 校验 evidence 存在、JSON 可解析；
- `meta.engine_version` == 当前最高版引擎（V2.4.1）；
- `fail==0`、`not_run` 为空、`pass>0`；
- 证据新鲜度（默认 24h）。
- 试跑结果（修复前旧证据）：**TOTAL 5 PASS / 2 FAIL**（V2.3.1、216h 旧），符合预期；
  探针完成后用它一键核验即可。

## 剩余（下一轮）

1. 等 both/all 两个 case 完成 → 用 `check_probe_evidence.py` 核验 → 复跑发布门禁
   （预期 PASS 30 / FAIL 1-2）。
2. 复跑 `final_acceptance --skip-service`（进程树安全终止修复后的首次完整验证）。
3. 事实语料战役 + acceptance 质量子门。
4. 打标签 app-V2.11.x / V2.4.1。
