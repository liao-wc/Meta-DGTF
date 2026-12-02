# AGI 生态闭环 · 第 27 轮：SA 自发布守护

## 链路

```text
自发布请求
  → self-release guard
  → 预检 health/余额/版本
  → 快照关键文件
  → app_release.py
  → 停止 App
  → 启动 App
  → 健康验证（版本 + warnings）
  → 成功收据 / 失败回滚
```

- 请求队列：dgtf_memory/autonomy/self_release_request.json；
- 状态：self_release_state.json；
- 心跳：release_guard_heartbeat.json；
- 审计：self_release_audit.jsonl；
- 快照：release_snapshots/；
- cooldown 1800s；
- supervisor 保活 release guard。

## 真实发布

```text
2.16.403 → 2.16.404 → 2.16.405
  405: state=success
  health=[]
  App 2.16.405
  guard heartbeat 在线
```

## 修复

- health 字段嵌套 app.version；
- release note 缺失自动生成；
- Windows breakaway 权限失败回退；
- GBK stdout 输出失败改为 UTF-8/ASCII。

## 测试

```text
18 passed
```