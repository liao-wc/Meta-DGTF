# App V2.15.73（2026-11-20）

## 全局性能优化 Round 2（读取缓存 + 体积去重）
- 统一控制文件解析缓存：2.5MB / 50 runs，按 (mtime,size) 缓存；status 稳态
  115ms → 0.1ms（首次 66ms），reconcile 用 force 取新对象防污染。
- 项目指纹缓存：两次 git 子进程 ~280ms → 60s 复用（首次 106ms，稳态 0.2ms）；
  git 调用合二为一。
- 提案 JSON 解析缓存：300+ 提案列表 96ms → 34ms；guard 状态稳态 4.5ms；
  提案保存显式失效。
- 配置读取缓存：effective_flat 每次 yaml.safe_load 两份 ~280ms → 0.2ms；
  侧栏/健康读数共用，文件变化自动失效（局部链路判据 43/43 PASS）。
- 侧栏本地链路读数复用 30s 内的探针结果；App 启动后台预热面板状态
  （guard / sidebar / local-chain），首屏不再等 ~0.7s。
- run.json 去重：stages 与 audit.stages、publication.audit 与顶层 audit 只落一份；
  27,055B → 17,513B（-35%），artifact 34,953B → 25,431B（-27%）。
- 审计复用 stage 刚写出的文本（少 2 次 open/run）；目录创建进程内去重。

## 门禁读数（Round 2 后）
- perf_sa_gate：chat p95 79.9ms → 64.4ms；run.json 17,533B；artifact 25,431B；
  plan 0.04ms；app dry 31.5ms（负载噪声，此前 21ms）。
- SA 单测 669 passed / 1 skipped；pipeline/audit 18 passed；状态/EML 53 passed。
- local_chain 判据 43/43 PASS（含 8 个变异体）。
