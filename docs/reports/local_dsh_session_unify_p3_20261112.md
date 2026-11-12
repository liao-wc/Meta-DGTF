# 本地会话统一 P3：绑定与流式接线（部分完成）

时间：2026-11-12 22:00 CST

## 实现

- 新增 `POST /api/agent/local/bind`；
- 本地会话首次统一执行前先创建并返回专用 DSH 会话；
- 前端统一对话先 bind，再调用 `/api/agent/local/chat`；
- 对话期间轮询 `/api/dsh/current/stream?sid=<绑定会话>`；
- 修复 keep-alive 连接复用旧 POST body 导致 `text_required` 的问题（读取前重置 `_post_body_read`）。

## 验证

绑定：

    local-p3-test2
    -> session-4835b4d9-7b7a-4045-8c59-3ed08e7bdadc
    created: true

统一执行：

    reply: 本地流式步骤成功
    reply_seq: 17
    local_session_id: local-p3-test2

流式轮询：

    本次回复过快，未捕获到 assistant-stream 步骤帧；
    按 sid 订阅接口与轮询代码已接入。

## 未完成

- 统一本地对话在页面上仍可能被 DSH 主会话实时镜像覆盖；
- 本地会话只回写最终回复，步骤/思考尚未稳定写入本地历史；
- 本地会话列表尚未展示绑定关系。