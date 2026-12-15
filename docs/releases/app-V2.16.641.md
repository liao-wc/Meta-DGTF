# App V2.16.641

## 修复：冷启动预算从 8.8–20.6s 降到 ~4s（HTTP 服务先 accept，预热并行）

### 怎么发现的

`app_audit` 的「App 冷启动预算 ≤ 10s」在 2026-12-16 反复红/绿漂移：
10.06s、11.3s、12.81s（另一次探测 20.61s），而更早轻载曾 5.22s。
连续三次直接跑 `app_startup_budget_check.py` 得到 10.11/18.31、8.82、12.81/20.61 —— 不是单次抖动。

给临时 server 的启动日志逐行打时间戳后发现：

```
4.56s  Meta-DGTF 应用已启动： http://127.0.0.1:<port>
...
11.48s  状态缓存：health / coordinator / ... 已后台预热
11.51s  /api/health 首次 200（冷启动计时结束）
```

根因：`server.py` 在 `print("应用已启动")` 之后、进入 `srv.serve_forever()` 之前，
同步跑了约 7s 的预热（git status、schedule_pareto、DSH events/messages 预取、
bindings 同步等）。`/api/health` 明明已有 `_app_health_fast()` 的 warming 快路径，
却因为 accept 循环还没启动而根本请求不到。

### 修法

- 在打印「应用已启动」之后立刻把 `srv.serve_forever()` 放进后台守护线程
  （`http-serve`），HTTP 端口马上可服务；后面的预热代码继续在主线程并行跑。
- 主流程尾部改为 `_http_serve_thread.join()`；清理路径先 `srv.shutdown()` 再
  `server_close()`，保证后台 serve 线程干净退出。
- 没有改变任何预热内容，只改变「何时开始收请求」；冷启动期间健康接口返回
  `_app_health_fast()` 已有的 `warming=true` 最小快照，UI/门禁都会继续轮询补全。

### 验证

- 修改后连续三次 `app_startup_budget_check.py`：**4.37s / 4.58s / 4.07s**（均一次通过，预算 10s）；
- `fast_gate` 61/61、`app_audit` 65 项 ok、`ui_audit` 13 项 ok；
- 无新增守护/端口残留，临时实例关闭后进程数回到基线。

### 影响面 / 回滚

- 只改 `dgtf_app/server.py` 的启动/关闭两处；回滚需还原这两处并回退
  `APP_VERSION` / 缓存串 / 相关文档版本号。
