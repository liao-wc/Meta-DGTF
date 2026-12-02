# SA 全栈产品开发能力 · Phase E：部署与外部发布安全门

## 已实现

- `生成部署产物 <project>`：
  - 构建/复制静态或 Go 产物；
  - deploy/manifest.json（文件 sha256）；
  - 一次性 gate（16 hex，1h 有效，未批准）；
- `部署 dry-run <project>`：
  - 校验每个文件 sha256；
  - 本地临时 HTTP GET index.html；
  - 检查 gate pending；
- `批准部署 <gate>` / `执行部署 <gate>`：
  - 必须先批准，gate 一次性、可过期；
  - 部署到 deployments/<product>_<timestamp>/；
  - 写 deployment.json 回执与回滚说明；
- `外部发布 <project>`：
  - 一律阻断，生成 publish request 回执；
  - 需外部平台目标/凭据 + 人类显式批准，绝不自动对外发布。

## 真实证据

```text
前端项目 deploy-demo
  生成部署产物：5 files + manifest + gate 738f4d3fe8f22f73
  部署 dry-run：PASS（5 checksum + http_index + gate_pending）
  批准部署：PASS
  执行部署：deployments/deploy-demo_20261202_132813 + deployment.json
  外部发布：BLOCKED（publish request 回执）
```

## 验证

- chat 单测：72 passed；
- dialogue eval：50/50 PASS（deploy_plan/deploy_dry_run/deploy_execute/publish_gate）；
- fast_gate：待跑；
- App 2.16.379，health=[]。

## 边界

- 本地受控部署已真实执行；
- 外部发布没有目标平台/凭据，仅生成阻断请求；
- 不会自动执行不可逆外部动作。