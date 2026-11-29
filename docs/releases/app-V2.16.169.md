# Meta-DGTF App V2.16.169

## 改进（SA 专属链路）

- SA unified 入口对 `调用 MCP 工具 sa-desktop.*` 走进程内 DISPATCH 直连：
  共享同一套桌面工具实现，不再每次启动外部 MCP 子进程。
- 实测 desktop_context：约 14s → 约 5.7s。

## 修复

- self_kernel 不再抢答动作任务（写入/读取/执行/打开等），
  避免“写入文件”被解释成知识讲解；文件写入走 action_governor。
- 实测文件写入 1.27s，回读 verified=true，文件真实存在。

## 说明
```text
只改 SA 专属 unified 入口与 self_kernel；普通模式未动。
```