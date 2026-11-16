# App V2.11.248 发布说明

日期：2026-11-16
主题：BGE 8771 本地嵌入服务随 App 常驻

## 修改

- _ensure_rag_embed 增加子进程存活检查，避免模型加载期间重复拉起；
- 探测等待从 30s 降为 3s，不再阻塞启动路径；
- 新增 _rag_embed_supervise 后台守护线程，App 启动即拉起 BGE，
  之后每 60s 检查，掉线自动恢复；
- main 启动时启动该守护线程。

## 验证

- 冷启动 App（BGE 停止）后 75s 内 /health 200；
- BGE 进程父子关系：App → rag_embed_service → 模型 worker；
- 无重复服务；
- system_check 的 BGE warning 消失。

版本号 2.11.247 → 2.11.248。
