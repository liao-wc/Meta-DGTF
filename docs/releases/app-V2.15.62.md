# App V2.15.62（2026-11-20）

## 长任务取消
- 新增 POST /api/super_agent/long/cancel，写入 cancel/<id>.json 标记。
- 长任务每步前检查取消标记；当前步结束后停止，保存 next 状态，可续跑。
- 独立详情页新增「取消」按钮，轮询 progress 显示「长任务已取消」。
- URL 的 id 参数优先于列表首项，避免取消错任务。
- 实机：lt-392e73c4 · 2 步 test → 第 1 步后取消 → step 1/2 · 长任务已取消。

## 验证
- UI 取消 E2E PASS
- source_delivery tests 14 PASS