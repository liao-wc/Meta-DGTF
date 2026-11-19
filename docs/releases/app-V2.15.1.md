# App V2.15.1（2026-11-18）· 修复：自主任务 500 + 错误日志噪声 · SA V0.14.0

## 一句话

2.14.0 的 M2 大爆炸删除把 `autonomy_loop.py` / `autonomy_templates.py` 一并删了，但 `autonomy_driver.py`、`/api/agent/mission` 与 App「自主任务」卡片仍在引用它们 —— 本次恢复这两个自包含模块，修掉 mission 全量 500（以及随之而来的 501 请求行污染）。

## 修复

| 现象 | 根因 | 处理 |
|---|---|---|
| `GET/POST /api/agent/mission` 全部 500（`cannot import name 'autonomy_loop'`） | 2.14.0 删除 `autonomy_loop.py`/`autonomy_templates.py`，但驱动与路由未同步移除 | 从 5c157d32^ 恢复两模块（纯状态机 + 模板库，无旧链依赖） |
| `/static/dgtf.ico` 501 `Unsupported method ('{"action":"templates"}GET')` | 上一条 500 在读完 POST body 前返回，keep-alive 连接里残留 body 被当成下一请求行 | 随 mission 500 修复消失；不再有未读 body 的错误路径 |
| `_app_err_8765.log` 长期 Traceback 误红 | 明文 HTTP 打到 TLS 端口 / 半开握手时 `handle_error` 打整段 traceback | `handle_error` 对 `ssl.SSLError/SSLEOFError/TimeoutError` 只记一行 `[net] ignored ...`；历史日志归档到 `archive/logs/` |
| UI 回归脚本在 GBK 控制台崩溃（`UnicodeEncodeError: '\xa5'`） | 读数台文本含 `¥`，脚本直接 print 结果 | 脚本 stdout/stderr 统一 reconfigure 为 UTF-8 |

## 验证

- `/api/agent/mission`：GET status / POST templates / POST preview 全部 200；
- `scripts/ui_automation_check.py`：14/14 PASS，浏览器无 SEVERE（此前 mission 500 + icon 501 两条）；
- `scripts/app_full_check.py`：ok=true，fails=[]，57 项；
- fast_gate：37/37 PASS；
- `app_version_check.py`：2.15.1 PASS。

## 边界

- 恢复的是「被误删且仍被引用」的模块，不是回退 2.14.0 的旧链清理；`route_kernel/closed_loop/…` 等仍保持删除。
- 仍在运行的 App 进程需要下次重启才会加载 `handle_error` 改动；mission 路由是懒加载，已即时生效。
- `autonomy_driver` 的任务执行仍走 `executor_port`（2.11.289 起的 dynamic fleet），本次不改路由策略。
