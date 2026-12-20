# App V2.16.661

## 修复：402 余额不足不再被当作可重试错误，避免 SA 长时无响应

### 现象

`super_agent_local_run_check` 报 `RemoteDisconnected`（客户端 90s）或
`TimeoutError`（240s），且 checks 为空——第一个 `unified/run` POST 就没返回。
py-spy 在请求进行中抓到 `dgtf-http_5` 线程栈：

```
SocketIO.readinto → OpenAICompatibleClient.complete (llm.py:301)
→ plan_action (action_governor.py:1180) → _sa_arch_run → Handler.do_POST
```

### 根因

`dgtf_engine/sa/arch/action_governor.py::_is_transient_cloud_error` 把
**402 / Payment Required（余额不足）** 与 429 一起列为 transient。
于是当云端 402 时，`_cloud_complete_retry` 会退避重试 3 次（每次 planner
timeout 30s），JSON 解析失败后再补 3 次——累积 200s+，HTTP handler 全程
不写响应，客户端先断开。

402 是**永久**错误（余额不足），重试 100 次也不会成功；429/限流/临时故障
才是可退避的 transient。

### 修复与判据

- `_is_transient_cloud_error`：移除 `402` / `Payment Required`，只保留
  `429` / `Too Many Requests` / `rate limit` / `temporarily unavailable`；
  `_cloud_complete_retry` 文档同步更正。
- 新增 `scripts/tests_sa_llm_retry.py`（10 项，自带变异体）：
  - 402 / Payment Required / Insufficient Balance 均判非 transient；
  - 429 系列仍判 transient；
  - mock client 实测 **402 只调 1 次**、429 重试到成功（3 次）。
- 接进 `fast_gate`（`sa_llm_retry`）与 `final_acceptance` STEPS；
  `tests_acceptance_semantics.py` A5f 清单 61→62 同步。

### 验证

- 新判据 10/10 PASS；`fast_gate` 62/62 PASS；
  `acceptance_semantics` PASS（A5f 数量一致）；快照数字判据 23/23 PASS。
- 402 不再空转重试，handler 可在首个永久错误后立即返回明确失败，
  不再把客户端挂到超时。

### 影响面 / 回滚

仅改变云端 LLM 402 错误是否重试；回滚只需把 `402` / `Payment Required`
加回 transient 列表并回退版本。429 退避行为不变。

### 外部条件说明

真实 local_run 端到端仍依赖 DeepSeek 账户余额（当前 Insufficient Balance）
或本地 planner 链路；本修复解决的是「永久失败也要空转数分钟」的响应性问题，
不改变余额不足这一外部事实。
