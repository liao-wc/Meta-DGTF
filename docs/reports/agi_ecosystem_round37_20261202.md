# AGI 生态闭环 · 第 37 轮：合伙人体验收尾 2

## 1) 日报精确时间

- policy daily_brief_at=HH:MM；
- partner_loop 到点才生成；
- 任务：日报时间 09:30。

## 2) 组合趋势多日

- portfolio_history 保留 365 行；
- 返回最近 120 天；
- 面板横条图使用全部历史。

## 3) 模板参数 UI

- kind：vite/python；
- with：header,router,api；
- 面板输入直接生成。

## 4) 提案优先级评分

- P1=100/P2=60/P3=30；
- 失败/发布/生态 +20；
- 陈旧/依赖 +5；
- 按分数排序。

## 实机

```text
APP 2.16.416
warnings=[]
pending=0
PAGE tplkind/tplwith/bar True
PH history=1
PP 10 scores [120,120,120,120] sorted=True
```

## 测试

```text
27 passed
```