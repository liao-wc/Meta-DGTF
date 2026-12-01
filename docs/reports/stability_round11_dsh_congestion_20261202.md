# 第11轮：DSH 拥塞根因治理

## 根因（实测）

- DSH 现有 2820+ 会话；session/list 单次直接探测约 4934ms。
- App 健康深探、面板/状态轮询反复打 session/list，占满 DSH 单通道。
- prompt 排队被 2s 客户端锁超时拒绝，工具任务直接失败。

## 修复

- session/list RPC 结果缓存 60s；会话列表缓存 TTL 3s→30s。
- 健康探针复用缓存，不再每轮打 5s RPC。
- UI DSH 流轮询 200ms→1s，减少通道争用。
- worker 状态轮询遇让路/瞬态忙不再终止任务，下一轮重试。
- prompt 保持 priority；状态调用让路。
- 新增本地只读工具快路（读文件/标题/行号/行数/列目录），
  简单任务不依赖 DSH，直接 sa_tool/local_fs。

## 真实证据

- 本地任务：「读取 README.md 第一行标题」→ 5.4s，
  executor=sa_tool/backend=local_fs，结果 Meta-DGTF-道生三阶模型。
- DSH 复杂任务：「运行 python -c \"print(1+1)\" 并只回答数字」→
  96s 完成，executor=dsh，结果 2（正确），无 busy 失败。
- SA 全套：900 passed / 1 skipped / 0 failed。
- fast_gate：42/42 PASS。
- App 2.16.314，health warnings=[]。

## 仍可优化

- DSH 2820 会话导致 list 慢：需要会话归档/清理策略。
- 复杂任务 96s：可增加进度流式反馈。