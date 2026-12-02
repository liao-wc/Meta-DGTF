# AGI 生态闭环 · 第 36 轮：合伙人体验收尾

## 1) 日报推送 App 消息

- autopilot partner tick 后调用 _sa_guard_feedback；
- 日报生成 → SA 消息；
- 自动执行提案 → SA 消息。

## 2) 扩展低风险动作

- allowlist 增加 项目体检；
- 项目体检检查文档/基线/失败任务；
- 提案执行只跑安全动作。

## 3) 组合趋势图

- portfolio_history 数据；
- 面板横条图（日期+分数）；
- 实测 history=1。

## 4) 模板参数化

- `模板新建 <name> --with header,router,api`；
- 生成 Header.tsx / router.ts / server.py；
- API 支持 with 参数。

## 实机

```text
APP 2.16.415
warnings=[]
pending=0
PAGE strace/sauto/tplnew/bar True
PH history=1
```

## 测试

```text
26 passed
```