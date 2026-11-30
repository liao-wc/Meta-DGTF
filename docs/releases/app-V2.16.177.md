# Meta-DGTF App V2.16.177

## 新增/修复（SA 专属）

- 短问答（无工具/写入、≤160字）跳过 11 层审计链，直接走 backend_dispatch；
- local_first 模式下：
  · `local_hybrid`（本地 Forge 4B / wackMall 35B）在闲聊任务中权重最高；
  · 工具任务仍由 engine/mission 等本地执行器优先；
  · 忽略 App 上下文里的非本地 preferred（如 workbuddy_chat）。
- 普通知识问答不再卡审计/落到 dsh 陈旧回答。

## 实测
```text
用一句话解释什么是光合作用：
  11.8s
  status=done
  backend=local_hybrid
  attempts：local_hybrid ok 4308ms
  答案正确：光合作用是…释放氧气的过程。
```