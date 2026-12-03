# 前沿路线 · 第 97 轮：click 回退 2/2

## 新能力

browser_sequence click 动作：
- selectors 列表逐个尝试
- 点击失败先 JS click，再重试一次
- 全部找不到 → click_not_found 中止

## 评测

1. 正确凭据 + click selectors ["#nope","#submit"]
   → 登录成功，WELCOME:SA_AGENT，URL home.html
2. click selectors ["#missing"]
   → ok=false，error=click_not_found
- 2/2 = 100%（CI 34.2–100）

## 发布

APP 2.16.499
warnings=[]
pending=0
余额 ¥22.65

## 说明

补齐了上一轮“probe 有回退但 click 没有”的缺口。

## 下一步

- P3：真实站点 probe+click 失败恢复
- P2：更多真实 issue
- P5：长任务多步