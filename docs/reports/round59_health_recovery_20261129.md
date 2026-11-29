# Round 59 健康恢复（2026-11-29）

## BGE 8771 恢复
```text
发现：rag_embed 进程存在但 8771 未监听，pid 文件残留 25796；
处理：清理全部 rag_embed 进程 → 删 stale pid → 重启 App；
结果：8771 监听 PID 28860，health ok，model=bge-small-zh-v1.5，dev=cuda。
```

## 证据刷新
```text
App selftest：PASS 613 / FAIL 0（临时 server，不碰 8765）；
app_selftest_latest 已刷新；
README selftest 数字 582 → 613 同步；
app_version_check 通过；
UI 全视图 16/16。
```

## guard 最终状态
```text
app_flapping：false
project_anomalies：仅 evidence_stale(acceptance_latest)
project_ok：true
auto_daemon：PID 23840，age 11.1s，stale=false
```

## 结论
```text
从 5 个异常降到 1 个低优先级 stale；
BGE 本地嵌入服务真实恢复；
不伪造 acceptance 新鲜度（完整验收成本高）。
```