# App V2.11.17（2026-11-11，PATCH · 性能优化）

## 改动

- 服务端热点缓存：status 1s、SA EML 2s、DSH 事件 4s。
- DSH 实时轮询 700ms → 1500ms。
- DSH/SA/活动/环境轮询增加 in-flight 互斥与后台标签暂停。
- 移除会话顶部“目标轮次/目标执行结果”注入，统一会话只显示 DSH 真实对话。
- 移除每 5 秒的 goal/execution 额外请求。

## 验证

- status 冷 1.2s → 热 11ms
- SA EML 冷 190ms → 热 9ms
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
