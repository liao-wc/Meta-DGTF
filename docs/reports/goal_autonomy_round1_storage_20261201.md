# 目标第1轮：基线 + storage 自治维护

## 基线

- App 2.16.234（夜间 SA 已自主升级到 2.16.233，12/12 native）。
- 小SA learning 356轮、feedback 884轮。
- 余额 ¥14.28 > ¥1。
- GPU/链路 12/12 effective。

## 修复

- storage_consistency_latest 过期 11.7h 导致 health warning。
- 夜间 SA 留下的 answer-gate/系统检查改动先验证：answer_gates 45/0，通过后提交 f44a5c0d。
- 新增 autopilot storage 自治维护：超过1h自动重跑；action=storage 手动入口。
- 发布 2.16.234。

## 验证

- 把快照 mtime 改成 7200s 前。
- POST action=storage：ok=true，exit=0，age_before=7200.2s。
- 刷新后 NEW_AGE=0.1s。
