# App V2.15.33（2026-11-19）

## 通用只读 App API + 自适应熔断
- 新增 app_read 工具：LLM 可读取任意只读 GET /api/ 路径。
- 路径守卫：必须 /api/ 开头，禁止 ..//，禁止 shutdown/restart/delete/exec/sign/approve 等危险词。
- 前端 _saControlExecuteAction 支持 app_read，结果进入结构化面板。
- 熔断器冷却改为指数退避：base × 2^(strikes-1)，上限 8×；记录 next_probe_at/cooldown_s。
- 熔断面板继续展示状态。

## 验证
- SA 全量 460/460
- App 自测 517/0