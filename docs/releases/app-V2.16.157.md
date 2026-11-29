# Meta-DGTF App V2.16.157

## 修复（SA 自迭代）

- hybrid 模式下 `llm_credentials.base_url()` 指向本地主车道，
  直接拼 `/user/balance` 会 404，余额显示 `--`。
- `current_balance()` 改为：云可用时使用 `local_only.cloud_base()`，
  用云 base 查询余额。

## 兼容
```text
本地 only 或获取云 base 失败时回退原 base，不阻断余额查询。
```