# App V2.15.77（2026-11-20）

## 全局性能优化 Round 6（DSH 首查阻塞 + 面板小接口缓存）
- /api/dsh/chats 首次调用 10.7s → 66ms：会话列表原来同步调 _dsh_current_asof()，
  冷启动会触发 DSH web base 发现（探测 40 个端口 + RPC，实测 8-11s）。
  现在列表只用非阻塞 as_of（有缓存即用、冷启动返回 0 并后台预热），
  App 启动预热线程同时完成 DSH 发现；过滤语义不变（后台拿到 as_of 后生效）。
- /api/agent/tasks、/api/agent/results、/api/dsh/sessions 增加 3s 展示缓存；
  新增任务 POST 后主动失效 tasks 缓存，避免「刚提交看不到」。
- 本轮所有改动均为读路径缓存/异步化，不改接口字段。

## 验证
- 函数级：_conv_list 首次 11,341ms → **66ms**；二次 46ms。
- 实机接口：见 docs/reports/perf_global_analysis_20261120_round6.md。
