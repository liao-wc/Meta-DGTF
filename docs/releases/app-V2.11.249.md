# App V2.11.249 发布说明

日期：2026-11-16
主题：BGE 8771 跨进程单实例化

## 修复

- rag_embed_service 改用 Windows 命名 Mutex：
  Local\DGTF_RAG_EMBED_8771
- 第二个启动进程立即打印 RAG_EMBED_ALREADY_RUNNING 并退出；
- 保留非 Windows 文件锁兼容；
- App 侧 _ensure_rag_embed 仍做子进程存活与健康检查，不重复拉起。

## 验证

- 当前仅一个 BGE 服务实例（父启动器+模型 worker）；
- 第二次启动 rc=0 且输出 ALREADY_RUNNING；
- /health 200；
- 端口 8771 单一监听者。

版本号 2.11.248 → 2.11.249。
