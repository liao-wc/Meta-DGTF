# AGI 生态闭环 · 第 15 轮：研究记忆去重与收尾验证

## 新增

- research_notes 写入去重：
  - 最近 50 条同问题不重复写；
  - 避免研究记忆膨胀；
- 研究回答仍实时检索。

## 最终验证

```text
health    warnings=[]
pending   0
MCP       sa_status 可调用
余额      ¥19.24
生态图    65/100 degraded
  critical_ok=True
  anomalies=['app_restart_hot','external_automation_action']
```

## 说明

- 生态 degraded 由本轮大量发布/重启造成，需 1h 冷却；
- 本轮起改用 hot_reload，不再重启 PID；
- 7 个相关测试 PASS。