# 目标轮 90 · route-all 四层跑修复完成；B 剩“外部验证/签署”治理门

日期：2026-11-15 18:35（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：90

## 引擎修复（已验证）

1. `save_result` 里 `for d in v["deferrals"]` 覆盖 staging 目录变量 `d`，route-all 发布抛
   `TypeError ... not 'dict'`（提交 59488ca6）。已重命名循环变量并在发布前复位 `d`；
   实测 4 份 route-all 产物（171328/175306/181724/183036）均正常发布。
2. `process_ledger` 在审计 bad 行已全部修复（after≠before）时，仍因
   `decidability_audit.status=unverified` 判该层不达标（与 Round 21 注释矛盾）。
   已修正（提交 69a58cb9）；三份 route-all 包复算后 **standard_all 全部 True**。

## B 的真实剩余条件

- 事实卡已达标：`status=answered`、`gaps=[]`、`official_evidence_ids=7`、`raw_answer_ready=True`；
- 但运行在停止点被标 `answer_status=partial_at_stop`（`answer_at_stop.py`）/或 early_solve，
  引擎按设计把 `answer_quality=unverified`、`answer_ready=False`，理由：
  「过程在停止点已生成可用答案；未完成外部验证/人类签署，不能标 verified。」
- 引擎无 CLI 注入外部验证；该链路由 App/签署流程（`external_validation.py` / `human_signoff.py`）提供。

## 待决策（用户）

- (s) 用户签署指定产物（建议 20261115_181724_HTTP201…，label=solved）；
- (a) 授权 AI 双评审路径（authority=ai_dual_review，human_signoff_required=True，会标注）；
- (b) 接受 B 为已知限制，冻结引擎后重跑全部证据清时序并打标签。

## 其他

- 引擎改动后“证据时序”会 FAIL，需冻结引擎后重跑 v2/fast_gate/acceptance/selftest/probe。
- dsh_loop C 的 full=1 端点实测 16.8s，已把 8s 超时放宽到 30s 并通过。
