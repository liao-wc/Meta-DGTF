# AGI 生态闭环 · 第 32 轮：自发布体验收尾

## 1) 时间线按版本折叠

- history groups；
- 面板 `<details>` 按版本折叠；
- 实测 6 组。

## 2) diff 高亮

- `diffout` 行级渲染；
- 新增绿色、删除红色；
- patches 4 个。

## 3) 回滚演练实际变更

- drill 增加 current_version / snapshot_version / would_change；
- 实测：
  - current=2.16.410
  - snapshot=2.16.409
  - would_change=4 files。

## 4) 策略审计

- `自发布策略历史` / API；
- 读取 auto_decisions self_release_policy；
- 面板“策略审计”。

## 实机

```text
APP 2.16.410
warnings=[]
pending=0
PAGE details/diffout/relPolicyHist True
GROUPS 6
DRILL ok would_change=4
POLHIST ok auto
```

## 测试

```text
22 passed
```