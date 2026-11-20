# App V2.15.72（2026-11-20）

## SA 运行性能优化（本机实测）
- EML 追加快路径：自反馈不再整湖回放 48MB memory.jsonl，只读尾行续 seq/clock；
  record_arch 中位数 466ms → 6ms（同机、同数据集）。
- EML 热文件压缩：--compact-semantic 归档 11682 条旧事件（语义按 key 保留最新）；
  48.1MB → 7.9MB，MemoryLake 整湖加载 1250ms → 313ms。
- 状态文件读缓存：feedback Q 表 / backend Q / semantic / action stats 按
  (mtime, size, ino) 失效缓存，写后同步，跨进程写入自动失效。
- action stats 批量写：同一次 run 的 3 条统计合并为 1 次读 + 1 次写。
- 审计去重：post_output 不再二次读取 staging run.json，secret/大小扫描复用同一份文本。
- 提案分诊缓存：分诊（300+ 文件遍历，~500ms）10s TTL，保存/人工操作显式失效；
  guard 展示 scan 5s 缓存，真正 autofix 仍新鲜计算。

## 门禁读数（优化后）
- perf_sa_gate：chat p95 127.9ms → 79.9ms（基线 45.6ms，限 250ms）；app dry p95 21.0ms；
  cold import 111ms；run.json 27KB；artifact 35KB。
- SA 单测：669 passed / 1 skipped（新增 4 条 EML/状态缓存回归）。
- fast_gate 37/37；App 全检 55 项 ok / fails=[]；系统检查 26 项 ok / fails=[]。
- EML 追加正确性：ID 连续（evt-035914/035915）、整湖回放可解析、tail_state 一致。
