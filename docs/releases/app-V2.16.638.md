# App V2.16.638

## 修复：DSH 凭据 YAML 每次 RPC 整读整解析，主服务打满单核

### 怎么发现的

2026-12-16 01:20 维护巡检跑 `fast_gate` 只过 57/61：

- `stale_red_evidence`：UI 审计 / App 审计两份新红（App 审计含「App 冷启动预算 ≤ 10s |
  startup=21.62s」、UI 平台内容停在「读数加载中…」）；
- `app_startup_budget`：两次测量 19.32s / 23.53s（预算 10s）；
- `readme_numbers` / `snapshot_numbers`：数字落后于 12-14 06:58 的证据。

顺带看进程：`pythonw` 主服务（pid 2248，`server.py --port 8765`）自 12-14 15:02
起已累计 **75,372 CPU 秒**；同一时间还挂着两个没有父进程的临时实例
（pid 1192 / 2296，端口 56956 / 60083，`--no-agent-daemon --local-chain-watchdog off`，
来自 12-15 的检查脚本泄漏，各烧 0.5~1 核）。三个进程合计占掉约 2.5 个核，
系统平均负载 40%，`app_static_budget` 也随之超时飘红。

### 根因（已实测）

1. 两个临时实例是检查脚本没清理的孤儿（父进程 26088 / 21832 已不存在），
   本次直接终止，端口释放，负载 40% → 6%。
2. 主服务 `py-spy` 热点：`_dsh_current_rpc` → `_dsh_current_cookie` →
   `yaml.safe_load(~/.dsh/.credentials.yaml)`。该凭据文件 **1.3MB**
   （1,344,795 字节），每次 `yaml.safe_load` 实测 **3.36s**；
   而 `_dsh_current_cookie` 每次 DSH RPC 都会整读整解析一遍。
   守护 / 看板轮询叠加后，主服务单核长期 100%。

### 修法

`_dsh_current_cookie` 按 `(路径, mtime_ns, size)` 缓存 `secret_b64`
（模块级 `_DSH_CREDS_CACHE`）：

- 凭据文件未变：零解析开销，直接复用；
- 文件变更（mtime / 大小变化）：下一跳自动重读，不吃旧凭据；
- 解析失败 / secret 为空不写缓存，仍按原路径抛异常（不改变降级语义）。

### 判据

`scripts/tests_dsh_unavailable.py` 增加 E 段（挂原门禁，不增门禁项）：

- E1 首次调用解析一次；
- E2 文件未变时命中缓存（`safe_load` 调用计数仍为 1）；
- E3 改写文件并推进 mtime 后重读（计数变 2）。

### 影响面 / 回滚

- 改动文件：`dgtf_app/server.py`（`_dsh_current_cookie` + 缓存声明）、
  `scripts/tests_dsh_unavailable.py`（E 段判据）；
- 行为：RPC 响应语义、cookie 内容、降级分支均不变，只是不再重复解析磁盘上未变化的凭据；
- 回滚：还原上述两文件并回退 `APP_VERSION` / 缓存串 / 相关文档版本号即可。
