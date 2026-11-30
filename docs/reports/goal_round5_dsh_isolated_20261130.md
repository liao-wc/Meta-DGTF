# 目标第5轮：DSH isolated 独立执行

- 新增 headless CLI 执行入口 /api/dsh/headless/run。
- isolated Web 会话创建/提交失败自动回退 headless。
- 实测 HEADLESS_OK 16.8s；ISOLATED_LINK_OK 39.9s，fallback=dsh_web_rpc_busy。
- coverage 增加 effective_available/fallback。
- App 2.16.220。
