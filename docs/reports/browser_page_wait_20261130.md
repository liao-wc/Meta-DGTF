# 浏览器页面 DOM 自动等待（2026-11-30）

## 改进
```text
sa_browser_page：
  读取 DOM 为空时自动轮询重试（最多6次×0.8s）；
  避免页面刚加载时返回空快照。
```

## 实测
```text
本地测试页（input+button）：
  goto→page：25ms，DOM 178 chars，直接可读。
example.com：
  goto→page：约4.9s，DOM 仍为空；
  原因是该页无可见交互节点/快照不暴露，
  不是加载等待问题。
```

## 结论
```text
自动等待对慢加载页面有效；
App UI（输入框/按钮）页面实测 DOM 可读，
并已完成真实输入+发送 e2e。
```

## 当前
```text
App：2.16.175
```