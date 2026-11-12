# DSH 执行验收阻塞记录

时间：2026-11-12 16:35 CST

## 已确认

- App 已登记并复用子1/子2/子3；`_pick_idle_child()` 返回子1。
- 四者闭环本地部分可运行：引擎答案、App 证据、治理、自学习均落盘。
- App 闭环 UI 可用：`四者闭环：已记录`。

## DSH 执行失败链路

1. `/api/dsh/sessions/new` 创建子会话成功；
2. `/api/dsh/sessions/prompt` 提交成功；
3. 子会话消息只有 4 条 user，180 秒内无 assistant；
4. 超时后已取消子会话。

## 宿主能力探测

以下 RPC 均返回 HTTP 404：

    session/resume
    session/activate
    session/select
    session/focus
    session/load
    session/open
    session/pin

说明当前 DSH Web RPC 没有从 App 侧激活已存在子会话的方法。

## headless 备选

    dsh headless "..."

返回：

    MISSING_CREDENTIAL: no API key for provider route "deepseek-official"

headless 进程拿不到桌面端凭据，不能直接作为执行器。

## 结论

DSH 桌面宿主只真正执行当前活跃会话；App 的 pin 切换不等于宿主会话激活。
从 App/后台创建或切换子会话，不能触发子会话的 assistant 运行。

## 人工确认项

- 是否允许使用当前 DSH 活跃会话作为执行器（会写入当前对话历史）；
- 是否为 DSH 提供可从 App 调用的会话激活接口；
- 是否允许为 headless DSH 单独配置可用 API 凭据；
- 或是否接受“DSH 执行在回合外 deferred”的验收口径。