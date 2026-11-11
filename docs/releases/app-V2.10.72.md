# App V2.10.72（2026-11-11，PATCH · Super Agent 融合 DSH 过程）

## 主题

Super Agent 视图与 DSH 会话视图融合；空闲切换、目标绑定、active 自动升降级。

## 改动

- Super Agent 会话视图内嵌 DSH 过程：思考/工具调用/工具结果/助手输出。
- DSH 过程每 5 秒刷新，可收起/展开，不再需要独立 DSH 视图。
- 空闲 30 秒切 Super Agent 融合视图，不再切独立 DSH 视图。
- 单 Super Agent 模式：首屏只保留 Super Agent；DSH 会话库/产物库改名。
- 目标 DSH 执行绑定：goal id/phase/revision；绑定漂移/过期检测。
- SA EML active 自动升降级：达标自动 active，失败≥2 自动回退 shadow。
- file 类别先验修为 state；worker 源码版本热替换。

## 验证

- App 全量验收：PASS
- Super Agent 融合 DSH 过程：PASS
- 空闲切 Super Agent 视图：PASS
- 目标绑定 ok：PASS
- active 8/8 跨类别：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
- Super Agent 对话输出区直接显示 DSH 会话过程（不再是底部独立面板）。
