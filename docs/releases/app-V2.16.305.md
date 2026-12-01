# Meta-DGTF App V2.16.305

## DSH 忙时重试

- session/prompt 遇 dsh_rpc_busy/client queue timeout 退避重试 3 次。
- 避免工具任务直接以“DSH 执行失败”收尾。
