# App V2.15.59（2026-11-20）

## 长任务续跑改异步 + 进度展示
- UI 续跑改为 async=true，不再阻塞 240s。
- 每 1s 轮询 unified/status?run_id=，显示 status / elapsed / final。
- 最长等待 300s；完成后刷新长任务列表。
- 实机：lt-e5c9a2fe 1/2 → 异步续跑 → done · 长任务完成 2/2。

## 验证
- UI async resume PASS