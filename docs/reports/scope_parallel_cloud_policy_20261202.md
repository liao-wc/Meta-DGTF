# Scope 推断 / 独立工作区并行 / 云默认关闭

## 1) scope 模板与自动推断

- 后端/API/server → server.py；
- 测试/test → src/App.test.tsx；
- 组件/component → src/components/<Name>.tsx；
- 样式 → src/index.css；
- 文档/README → README.md；
- 部署/docker → Dockerfile + docs/DEPLOY_CLOUD.md；
- 未命中 → src/App.tsx（保守串行）。

## 2) 独立工作区并行合并

- 同波次并行任务各自复制独立工作区；
- 在独立工作区调用 remote LLM；
- 按 scope 过滤生成文件；
- 合并到主项目：路径不冲突→workspace_merge；
- 同路径冲突→serial_conflict 串行回退；
- TASK_STATE/stage 记录 workspace_isolated、merge_mode。

## 3) 云默认关闭

- `_standing_approvals.external_publish` 默认 false；
- webhook/云目标执行前检查；默认返回 `cloud_publish_disabled`；
- Dockerfile/Render/Fly/webhook/批准门能力仍保留；
- 需显式 STANDING_APPROVALS external_publish=true 才可外部发布。

## 验证

```text
test_infer_task_scope_templates PASS
test_task_conflict_groups_parallel_scopes PASS
test_autonomous_delivery_parallel_wave PASS
test_autonomous_delivery_v1 PASS
云默认关闭：EXEC cloud_publish_disabled PASS
```