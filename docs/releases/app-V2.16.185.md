# Meta-DGTF App V2.16.185

## 新增

- `POST /api/sa/local_answer`：
  直接走本地 local_hybrid（Forge 4B / 35B），
  返回 answer / backend / note / ms；
  不经过云端，不进入 11 层审计。

## 用途
```text
给 App/外部客户端一个低延迟本地问答入口；
普通模式未动。
```