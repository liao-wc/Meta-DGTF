# 前沿路线 · 第 96 轮：probe 回退 2/2

## 新能力

browser_sequence probe 动作：
- selectors 列表逐个尝试
- optional=True：全部失败时记录 probe_errors 并继续
- optional 缺失：返回 probe_not_found 中止

## 评测

1. selectors ["#nope","#submit"] → 命中 #submit，text=Login
2. selectors ["#nope1","#nope2"] optional → 不崩溃，记录 1 条 probe_error
3. selectors ["#missing"]（必需）→ ok=false，error=probe_not_found
- 2/2 = 100%（CI 34.2–100）

## 发布

APP 2.16.498
warnings=[]
pending=0
余额 ¥22.76

## 下一步

- P3：probe+click 多步失败恢复
- P2：更多真实 issue
- P5：长任务多步