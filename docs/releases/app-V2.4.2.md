# App 2.4.2

- 修复：DSH 守护线程在会话列表 RPC 失败时未捕获异常，导致 dsh-guard 线程退出并写 Traceback。
- 修复：last_session_id 读取失败不再终止守护循环；失败只写 last_session_id_error 留痕。
- 版本：App 2.4.2，缓存串 2.4.2-release。
- 验证：app_version_check、app_full_check、file_integrity_check。
