# SA 前沿智能体路线图（AB 合并目标）

## 目标

```text
前沿级专用自治工程代理
A：官方 benchmark / 陌生大型代码库 / 浏览器、电脑操作
B：研究→交付→发布→回滚→审计→长任务闭环
```

## 当前进度

```text
内部 44 任务
codebase 5/5
codebase_external 5/5（psf/requests）
browser 1/1
官方 SimpleQA grader 模板；20/20 与旧 judge 一致
外部 n=400 judge 58.2%（旧 judge）
App 2.16.438，health=[]，pending=0，余额 ¥3.78
```

## AB 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| A1 | 官方 grader 模板 | ✅ |
| A2 | 浏览器工具 | ✅ |
| A3 | 陌生大型代码库 | ✅ 5/5 requests |
| A4 | 官方口径复测 | ✅ 20/20 一致 |
| A5 | 官方 benchmark 全量 | 未开始 |
| B1 | 工程闭环 | ✅ |
| B2 | 长任务/恢复 | ✅ |
| B3 | 专用前沿验收 | 未开始 |

## 下一步

- A5：官方 benchmark（非公开子集）；
- B3：定义专用工程前沿验收；
- 余额较低，优先低成本评测。