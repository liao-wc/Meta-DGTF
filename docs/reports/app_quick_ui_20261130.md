# App 快答 UI 短路（Round 98，2026-11-30）

## 用户路径
```text
普通模式输入框输入简单问候/状态问题 → 直接快答，不建 DGTF 任务。

触发：
  你好 / 谢谢 / 在线状态 / 你是谁 等短问题
  非 /命令、非 DSH/Agent 模式

行为：
  POST /api/quick/answer
  展示 source/model/answer
  失败自动回退正常任务链
```

## 后端快答
```text
云臂优先：deepseek-chat，12s 超时，失败回退本地 forge 4B。
实测：
  你好：825ms（云），原本地 38s；
  在线状态问题：793ms（云），原 45s 超时。
```

## 验证
```text
App 2.16.165
served /static/app.js：
  HAS_QUICK=True（快答 · 文案）
  HAS_API=True（/api/quick/answer）
warnings=[]
```

## 提交
```text
71373307 release(app): 2.16.165 UI quick answer shortcut
d0b113c7 release(app): 2.16.164 quick answer cloud first
08b672aa release(app): 2.16.163 simple auto questions use fast lane
```

## 待办
```text
1. 用真实浏览器点击验证 UI 快答（不只静态 served JS）；
2. 深度任务链路仍慢，保留质量模式但需要进度反馈；
3. FastGate/完整验收重跑。
```