# App V2.11.265 发布说明

日期：2026-11-16
主题：远端密钥接线 + 执行器显式选择；写路径被余额阻断

## 改动

- `RemoteExecutor` 从项目根 `.env` 读密钥（`Super_Agent_API_KEY` → `DEEPSEEK_API_KEY` → `DGTF_API_KEY`），
  读到后写入进程环境供 `OpenAICompatibleClient` 使用；全程不打印密钥。
- `pick()` 支持 `executor = dsh | remote | local | mission` 显式指定，不再只能按权限猜。
- 驱动与 `POST /api/agent/mission` 透传 `executor`。

## 实测（关键）

真机写任务：`blocked`。直连诊断打印每个 phase 的错误：

```
phase 0   HTTPError: HTTP Error 402: Payment Required
phase 1   HTTPError: HTTP Error 402: Payment Required
phase both HTTPError: HTTP Error 402: Payment Required
phase all  HTTPError: HTTP Error 402: Payment Required
final     [未检测到文件变更] … status=done stop_reason=write_not_executed
```

**402 = 账户余额不足。** 这与 DSH 的"余额不足"是同一件事：
两条付费路径（DSH 云端、DeepSeek API）同时不可用，写路径今晚无法端到端验证。

## 结论

- 代码侧已就绪：一旦账户充值，`executor=remote` 即可直接跑，无需再改代码；
- 免费路径只有"结构化动作 + 确定性执行"（不让模型选工具），本版未实现；
- 本次没有覆盖任何既有证据，没有把 `blocked` 伪装成 `done`。
