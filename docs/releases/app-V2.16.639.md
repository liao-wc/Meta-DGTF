# App V2.16.639

## 修复：DSH 忙时 `_ensure_dsh_web_base` 每次退化成 80 端口扫描，主服务持续占 ~50% 单核

### 怎么发现的

提交上一轮修复（`app_system_check` / `work_backup`）时，pre-commit 的 `fast_gate`
卡在 `app_startup_budget`：两次测量 `10.89s / 15.83s`（预算 10s），而此前同一版本
曾正常通过。采样主服务（pid 3712，02:15 自重启后的实例）：

- 线程 `super-agent-guard` 单线程持续吃 ~54% 核（psutil 4s 窗口 2.17s CPU）；
  调用栈：`_dsh_current_rpc` → `_dsh_current_web_base` → `_ensure_dsh_web_base`
  → `_dsh_scan_rpc_bases` → `_dsh_probe_port`。
- 独立计时（同一台机、DSH 在 `127.0.0.1:63675` 正常监听）：

| 调用 | 耗时 | 结果 |
|---|---|---|
| `_dsh_listener_ports()` | 0.94s | 已包含 63675 |
| `_dsh_probe_port(63675)` | 0.20s | ok |
| `_dsh_probe_rpc_detail(63675, timeout=1.2)` | 5.8s wall | False（TimeoutError） |
| 同上 `timeout=2.5` | 2.5s | False（TimeoutError） |
| 同上 `timeout=8.0` | 9.99s | True |
| `_ensure_dsh_web_base(auto_start=False)` | **7.69s** | `''`（转而扫 80 个端口） |

### 根因

DSH 会话量大时 `session/list` RPC 实测约 10s；而 `_ensure_dsh_web_base` 里面
用 `_dsh_probe_rpc_base` 确认端口，默认超时只有 1.2s ⇒ 必然超时 ⇒ 已知端口
被否掉，接着 `_dsh_scan_rpc_bases()` 扫最多 80 个本地端口（deadline 6s）。
`_DSH_PROBE_CACHE` 只缓存 10s，而 `super-agent-guard` 每 30s 轮询一次 ⇒
每轮都要付一次 ~8s 扫描；之后 `_dsh_current_web_base` 才靠候选里的
`dsh_web_url.txt` 端口存活判定拿到地址。CPU 因此长期被压在 50% 左右，
并连带 `app_startup_budget` / `app_static_budget` 这类独占测量门禁偶发飘红。

### 修法

`_ensure_dsh_web_base` 在扫描端口之前，先按 `_dsh_current_web_base` 已有的
同款口径信任 App 自己持久化的 `dgtf_memory/dsh_web_url.txt`：

- `_DSH_WEB_BASE_CACHE` 60s 内有效直接返回；
- 否则若 `dsh_web_url.txt` 存在且端口 `_dsh_probe_port()` 探活成功（纯 HTTP
  探活，不依赖慢 RPC），即为当前 base，写回 `_DSH_PROBE_CACHE`（10s）与
  `_DSH_WEB_BASE_CACHE`（60s）并返回；
- 文件缺失或端口已死时，保持原逻辑：按进程名/端口发现 → RPC 确认 → 扫描 → 自愈。

### 验证

- 单测式直接调用（新代码）：`_ensure_dsh_web_base(auto_start=False)` 0.27s 返回
  `http://127.0.0.1:63675`（原来 7.69s 返回空串）；
- 重启 App 后 `/api/dsh/current/status` 200；主服务 CPU 采样明显回落；
- `fast_gate` 复跑 **61/61**（`app_startup_budget` 转绿）。

### 影响面 / 回滚

- 只改 `dgtf_app/server.py` 的 `_ensure_dsh_web_base`；
- 风险点仅在「`dsh_web_url.txt` 指向别的、恰好存活但不是 DSH 的服务」时误认 base
   —— 与 `_dsh_current_web_base` 既有信任口径一致，且 DSH 地址只由 App 自己
  persist；真正 RPC 调用仍会因鉴权失败而走降级分支；
- 回滚：还原 `_ensure_dsh_web_base` 改动并回退 `APP_VERSION` / 缓存串 / 相关文档版本号。
