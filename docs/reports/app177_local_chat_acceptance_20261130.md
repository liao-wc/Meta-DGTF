# App 2.16.177 本地优先短问答验收（2026-11-30）

## 结果
```text
问题：用一句话解释什么是光合作用
  14.2s
  status=done
  backend=local_hybrid
  attempts：local_hybrid ok 5634ms，cost=1
  无云端调用
  答案正确

App 自检：618 PASS / 0 FAIL
```

## 机制
```text
短问答（无工具/写入、≤160字）跳过 11 层审计，直接 backend_dispatch；
local_first 下 local_hybrid 权重最高；
忽略 App 上下文里的非本地 preferred。
```