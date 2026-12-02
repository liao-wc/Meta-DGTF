# 本地优先部署（D 模式）

## 决策

- 只做本地部署，不执行真实云发布；
- 保留云部署能力：Dockerfile / render.yaml / fly.toml / webhook 适配器 / 显式门。

## 本地部署真实验证

```text
产品：deliver-fullstack-obs
部署门：7fb27ddb42d3f44e
路径：deployments/deliver-fullstack-obs_20261202_201809
runtime:
  local_health PASS  (真实启动 server.py)
  local_api    PASS  {"items": []}
status: deployed
```

## 云能力（不执行）

- 交付自动生成 Dockerfile、.dockerignore、render.yaml、fly.toml、DEPLOY_CLOUD.md；
- 质量门 cloud_readiness 校验 Dockerfile/CMD/Render/Fly；
- 外部 webhook 适配器已验证过 zip 上传；
- 默认不调用任何云，不会伪造云发布。

## 状态

- 本地部署：复制产物 + 启动 + health/API 验证 + 回执 + 回滚目录；
- 云部署：能力就绪，等待目标/凭据且默认关闭。