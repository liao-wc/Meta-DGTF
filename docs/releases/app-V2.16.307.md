# Meta-DGTF App V2.16.307

## 对话 DSH 会话解析兜底

- bind 失败不再用空 dsh_sid 起 worker。
- 统一解析：复用绑定 → priority 创建 → 主会话回退 → 明确报错。
