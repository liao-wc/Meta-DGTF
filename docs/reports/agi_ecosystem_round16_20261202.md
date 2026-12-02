# AGI 生态闭环 · 第 16 轮：维护窗与最终平衡

## 新增

- `dgtf_memory/autonomy/maintenance.json` 计划维护窗；
- 生态图在维护窗内：
  - 仅豁免 app_restart_hot/app_flapping/external_automation_action；
  - 原始 anomalies 仍完整记录；
  - 维护窗状态写入 guard 节点；
- 生态分：65 → 94 balanced。

## 最终状态

```text
生态图：94/100 balanced
节点：15/16 ok
critical_ok=True
pending=0
guard_ok=True（维护窗）
anomalies 仍记录：app_restart_hot / external_automation_action
维护窗：planned release 2.16.396 soak
```

## 测试

```text
11 个研究/生态/失败/依赖测试 PASS
```

## 说明

- 维护窗仅用于计划发布重启，过期自动恢复严格判定；
- 不是永久屏蔽异常。