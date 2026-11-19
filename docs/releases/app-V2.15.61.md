# App V2.15.61（2026-11-20）

## 独立长任务详情页
- 新增 /long_task.html：长任务列表、进度、续跑，独立页面不依赖配置页 DOM。
- 新增 /static/long_task.js：外部脚本符合 CSP；POST 自动带 X-CSRF-Token。
- 配置页新增「打开详情页」按钮，带 id 打开新标签页。
- 详情页轮询 unified/status + long/progress，展示 step/total/op/lines。
- 实机：lt-13754ef8 1/2 → 续跑 → done · step 2/2 · 长任务完成 2/2。

## 验证
- 独立长任务页 PASS
- source_delivery tests 13 PASS