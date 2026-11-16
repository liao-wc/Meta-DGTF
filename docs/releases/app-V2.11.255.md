# App V2.11.255 发布说明

日期：2026-11-16
主题：按需拉起真正生效（DSH 未运行时提交不再死路一条）

## 现象

2.11.252 关掉端口守护后，在 App 里提交任务（DSH 未运行）返回：

```
HTTP 400  {"ok": false, "error": "unknown url type: '/api/session/prompt'"}
```

DSH 始终没被拉起 —— `dsh_resilience.json` 的 `autostart.kicks` 一直是 0。

## 根因

DSH 未运行时 `_dsh_current_web_base()` 返回空串，`_dsh_current_rpc` 拼出的是相对 URL
`/api/session/prompt`，`urllib` 抛 `ValueError("unknown url type")`。该异常先被
`except ValueError` 当作「参数错」返回 400，既没进 `_dsh_classify_exc`，也走不到
`_dsh_kick_autostart`。于是「提交失败 → 拉起 DSH」这条链在最需要它的时候是断的。

## 修改

- `_dsh_current_prompt` 入口：非 dry-run 时先探一次 web base，为空则
  `_dsh_kick_autostart("submit_no_base")` 后抛 `RuntimeError("dsh_unreachable: ...")`；
- `_dsh_classify_exc` 增加 `dsh_unreachable` 关键词识别，避免被归成 `dsh_error`；
- dry-run 行为不变（它本来就不依赖 live RPC）。

## 行为

| 场景 | 2.11.254 | 2.11.255 |
|---|---|---|
| DSH 关闭时提交 | 400 + unknown url type，DSH 不动 | `dsh_unreachable` + 拉起 DSH，重试即通 |
| DSH 运行中提交 | 正常 | 不变 |
| dry-run（无 DSH） | 返回会话解析结果 | 不变 |

## 验证

- `python -m py_compile dgtf_app/server.py` 通过；
- 实测：非 dry-run 提交 → `autostart.kicked=true`，约 20～30s 后 DSH 进程出现；
- `fast_gate` 32/0；`app_version_check` 通过。
