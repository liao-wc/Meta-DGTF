# 会话自动追踪最新消息

时间：2026-11-12 20:15 CST

## 新增

- 会话栏显示「跟随中 / 已暂停」；
- 点击可切换自动追踪；
- 用户上滚自动暂停，点击恢复并立即滚到底部；
- 运行中 8 秒未手动滚动也会自动恢复跟随。

## 历史会话状态

- 下拉选项：运行中 / 完成 / 失败 / 中断；
- 载入历史会话后，会话栏也显示该会话状态。

## DSH 流式接口

- 新增 `/api/dsh/current/stream`；
- 后端通过 `session/control` / `session/follow` remote mux 连接 DSH；
- 前端增加逐 token 预览节点 `#dsh-partial`；
- 当前实测：WebSocket 已连接，target 为主会话；
- 助手开始逐 token 生成时，预览节点显示「思考中… / 正在输出… / 工具调用生成中」。

## 实测

    跟随中 → 已暂停（点击切换正常）
    stream.connected: true
    stream.target: session-e1e0aa52-f10b-4dbf-b12a-67c1ae9f4925
    stream.error: ""

## 边界

当前会话正处于工具执行阶段，尚未捕获到新的 assistant-stream token 帧；
durable 记录仍按步骤边界追加，逐 token 预览在模型开始生成后出现。