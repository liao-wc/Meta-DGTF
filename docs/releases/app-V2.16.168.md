# Meta-DGTF App V2.16.168

## 改进（SA 专属链路）

- `/api/super_agent/unified/run` 增加“显式确认命令”确定性 shell 快路径：
  任务含 `运行命令：… 确认执行` 且 permission=danger-full-access 时，
  直接单次 subprocess 执行并写 `sa_direct_shell_audit.jsonl`。
- 避免旧回退链 5–20s；只改 SA unified 入口，不动普通模式。

## 实测
```text
命令：echo SA_DIRECT_CONFIRM_OK 确认执行
kind=app_action，status=done，backend=sa_core
热路径约 3s，冷启动约 7s；旧回退链约 20s。
```