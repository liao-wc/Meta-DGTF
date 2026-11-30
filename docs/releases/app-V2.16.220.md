# Meta-DGTF App V2.16.220

## DSH isolated 独立兜底

- 新增 /api/dsh/headless/run：本机 dsh headless CLI 执行入口。
- submit_isolated(backend=dsh) 在 Web 隔离会话创建/提交失败时自动回退 headless。
- 结果仍归 SA，写 isolated trace；不占用用户当前 DSH 会话。
- 实测：HEADLESS_OK 16.8s；隔离链路 ISOLATED_LINK_OK 39.9s，fallback=dsh_web_rpc_busy。

## 覆盖

- coverage 对 dsh 增加 effective_available + fallback=headless-cli。
