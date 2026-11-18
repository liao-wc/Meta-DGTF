# App V2.15.8（2026-11-18）

## 自主状态修复
- /api/autonomy/status 的 sensors 改为 check_app=True。
- 这样 status 能真实返回 App 与 DSH 健康，而不是 app_down/dsh=null。
- guard 状态与 DSH 守护数据可在自主面板/API 直接看到。

## 验证
- SA 全量单测 337/337 PASS（skipped=1）
- fast_gate 37/0
- App 2.15.8
