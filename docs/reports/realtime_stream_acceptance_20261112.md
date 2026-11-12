# 实时流式输出与实机验收

时间：2026-11-12 20:35 CST

## 实时流式输出

- 新增 `dgtf_app/dsh_stream.py`；
- 通过 DSH remote mux 的 `session/follow` 订阅 assistant-stream；
- 新增 `GET /api/dsh/current/stream`；
- 前端 `#dsh-partial` 逐 token 预览；
- 内部 reasoning 不逐字展示，只显示「模型思考中…」；
- 流结束立即移除预览，避免与正式消息重复。

## 实际帧验证

    子会话 session-6989c45e...
    FRAME start
    CHUNK block-start
    CHUNK reasoning-delta Only
    CHUNK reasoning-delta  reply
    CHUNK reasoning-delta  exact
    CHUNK reasoning-delta .
    CHUNK reasoning-delta  No
    CHUNK reasoning-delta  tools
    CHUNK block-end
    CHUNK block-start
    FRAME end
    chunks: 17

## 页面/交互修复

- 修复 DSH 模式被迟到的自动恢复覆盖：用户 3 秒内主动切换优先；
- 历史会话下拉与载入头部显示运行中/完成/失败/中断；
- 会话跟随按钮：跟随中 / 已暂停，可切换；
- UI 自动化回归：ok=true。

## Super Agent 调度

    计划：3 子会话 · govern → dispatch_parallel → collect → unify → learn → restore_main
    queue_id: dshq-39609f42a3c4
    status: done
    elapsed_s: 14.5
    sources: 子1 / 子2 / 子3

## 实机验收

- `app_performance_ux_check.py`：ok=true
- `app_e2e_task_check.py`：ok=true
- `ui_automation_check.py`：ok=true
- `app_full_check.py`：ok=true，fails=[]
