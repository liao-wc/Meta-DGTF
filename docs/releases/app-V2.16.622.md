# Meta-DGTF App V2.16.622

## 内容

三件事：证据时效判据、常驻路径弹窗抑制、判据去活数据依赖。

### 一、证据健康加时效判据（`scripts/local_model/audit_evidence_health.py`）

此前只判「`fail==0 && pass>0`」，**完全不看证据多旧**。实测本机：

- `app_selftest_latest.json` **161 小时**未刷新仍显示 PASS
- `probe` 证据 **598 小时**（25 天），且是 **V2.4.1** 时代生成（引擎已 V2.4.5）
- 项目里早就有 `check_probe_evidence.py --max-age-h 24`，但**没接进任何门禁**

这就是「证据层让门禁恒绿」。现在：

- 入库证据（`v2_tests` / `app_selftest`）超龄 = **FAIL**，阈值默认 168h
  （`DGTF_EVIDENCE_MAX_AGE_H` 可调；7 天能在「连红 11 天没人发现」的中途拦住）
- 每条都打印实际年龄与阈值，**新鲜度必须可见**
- `probe` 降为信息项：`outputs/` 被 gitignore，**不阻塞**
  （否则没有 outputs/ 的 checkout 永远无法提交），但年龄与引擎版本偏差照实打印

判据有牙实测：阈值调到 0.01h → `v2_tests`/`app_selftest` 判红，退出码 1。

### 二、常驻路径弹窗抑制（6 处）

用户反馈「又弹命令窗口」。2.16.621 已修门禁链与 agent_scheduler；这次补齐常驻高频路径：

| 位置 | 说明 |
|---|---|
| `dgtf_engine/sa/sa_core.py:836` | 执行命令核心，**最高频** |
| `dgtf_engine/sa/chat_orchestrator.py:4138` | vite dev（原只有 NEW_PROCESS_GROUP，缺 NO_WINDOW） |
| `dgtf_engine/sa/chat_orchestrator.py:5936/6186/6310` | e2e 测试 server |
| `dgtf_app/agent_console.py:2156` | 交互会话子进程 |

不动的两处：`agent_console:1930`（已有 `0x08000000`+`SW_HIDE`）、
`watchdog:126`（用 pythonw，本身无控制台）。

判据 `tests_no_console_window.py` 扩到 7 项：除 `GetConsoleWindow()` 实测外，
逐个扫描 5 个常驻文件的 9 个 Popen，`**kwargs`/`**kw` 形态会回文件确认标志；
另带变异体自检（植入缺标志调用必须抓到）。

### 三、判据去活数据依赖（三个 stale 判据重写）

★ 实测暴露：`agent_daemon` 每 60s 消费真实 `goals.json`，pending 从 3 变 1，
三个 stale 判据断言「3 个 pending」**当场假红**。判据锚在活数据上必然间歇性失败。

改为自建夹具 + 注入 `dirty_count`，并新增自洽断言（扫描行数 == 文件里 pending 数）。
保留一条只读断言：真实 `goals.json` 哈希前后不变。

**顺带的真实证据**：daemon 消费了 `g-e341333e189c` 与 `g-3645608e0531`，
**唯独跳过 `g-d120b2c11a71`**（前提失效那个）——说明 stale gate 在生产环境真的生效了。

### 门禁

- `fast_gate` **55 / 55**
- `evidence items=4 fail=0 (阈值 168h)`
