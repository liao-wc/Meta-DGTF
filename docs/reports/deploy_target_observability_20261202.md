# 部署目标适配器 + 生产观测门（#2/#3）

## #2 部署目标

- `docs/DEPLOY_TARGET.json`：local / webhook / generic_webhook；
- 部署产物递归包含 dist assets + server.py；
- zip 打包上传，支持 Bearer token env；
- 未配置目标/缺 token 明确失败；
- 批准门 + 执行门保持。

验证：本地 webhook 接收器实际收到 49,295 bytes zip，HTTP 200。

## #3 生产观测/安全

生成后端自动加固：

- `/health`：ok/status/version/uptime；
- `/metrics`：requests/errors/uptime；
- 安全头：nosniff / DENY / no-referrer / CSP；
- 结构化请求日志；
- 可观测性 pytest 测试。

真实交付 `deliver-fullstack-obs`：

```text
E2E PASS（backend_health + security_headers + 页面）
backend tests 2 passed
typecheck/test/coverage 全 PASS
最终签署门 ae68166586345cde
交付包 deliveries/deliver-fullstack-obs_20261202_195253
```

## 待继续

- #4 复杂业务多轮任务规划与状态维护；
- #5 人类门最小化 standing approval。