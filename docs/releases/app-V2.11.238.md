# App V2.11.238 发布说明

日期：2026-11-15
主题：CADF case_id=0 被吞导致投票偶发 bad_case_id

## 根因

- 前端在部分响应下把 case_id 作为 JSON 数字 0 提交；
- 后端使用 str(_cb.get("case_id") or "")；
- Python 中 0 为假值，被转成空字符串；
- 结果返回 bad_case_id，投票不落盘。

## 修复

1. 后端仅对 None 做空串兜底，保留 0：
   str(_case_raw if _case_raw is not None else "")
2. 前端显式 String(_cadfBlindCase)。

## 验证

- cadf_blind_ui_check PASS；
- 直接 POST case_id=0 返回 ok=true，stats votes=1；
- 测试票已回滚，votes=0。

版本号 2.11.237 → 2.11.238。
