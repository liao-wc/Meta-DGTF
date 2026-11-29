# Meta-DGTF App V2.16.167

## 修复（SA 专属链路）

- `/api/super_agent/unified/run` 在直连运行时之前增加确定性窗口列举；
- “列出当前可见窗口标题，并说明…” 长句不再落到 LLM 工具链等 25s；
- 只改 SA unified 入口，不动普通任务模式。

## 实测
```text
列出当前可见窗口标题，并说明你有几个窗口可见：
  1100ms，kind=app_action，status=done，backend=sa_core
看看当前有哪些窗口：
  193ms，kind=app_action，status=done
```