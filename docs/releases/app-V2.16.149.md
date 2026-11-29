# Meta-DGTF App V2.16.149

## 新增

- `/api/health` 新增 `mutual`：Agent 签名回执状态、后端签名回执状态。
- Super Agent 概览新增“双向监督”一行：Agent ok/warn、后端签名 ok/warn、agent age。

## 背景

Agent 与后端已互相 HMAC 签名监督；现在把状态接到同一页，
用户不需要翻日志才能判断双方是否都在线且互相认可。

## 兼容
```text
只增字段与一行 UI，不改既有字段语义。
```