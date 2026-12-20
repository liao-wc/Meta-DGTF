# App V2.16.651

## 修复：生态图仍把退役 8772/8773 当 off 节点 + DSH 端口写死 65388

### 背景

12-18 SA 日报生态仍显示 `degraded 65`。排查 `ecosystem.build_graph()`：
- 仍检查已退役的 legacy 0.5B 8772（标 critical）与 shim 8773，恒 off 导致
  `critical_ok=False`，生态分被压到 60–65；
- DSH 节点写死 `127.0.0.1:65388`，而当前 DSH 端口由 App 持久化在
  `dgtf_memory/dsh_web_url.txt`（实测 55400），节点恒 off。

### 修复

- `dgtf_engine/sa/ecosystem.py`：
  - `_hybrid_mode(root)` 判定 hybrid 部署（hybrid_chain 或配置 base_url 8080/8081）；
    hybrid 下 8772/8773 节点标 `retired`、非 critical，并从评分分母剔除；
  - `_dsh_url(root)` 读 `dgtf_memory/dsh_web_url.txt`，缺失才回退旧默认；
  - balance 增加 `nodes_retired`，节点总数按有效节点统计。
- `scripts/test_ecosystem_hybrid.py` 5/5（DSH 持久化地址、legacy retired 不计分、
  critical 不被拖假、balance balanced）。

### 验证

- `scripts/test_ecosystem_hybrid.py` 5/5；`fast_gate` 61/61；`selftest` 627/627；eval 9/9。
- 实跑 `ecosystem.build_graph()`：legacy 8772/8773 显示 retired 且不计分、DSH 节点使用
  `dsh_web_url.txt` 持久化地址；当前实测仍 degraded 65 是因 DSH 宿主再次退出导致
  health `dsh_web` 告警与 guard `evidence_stale`（`guard_ok=False` 上限 65），不是本修复项。
- SA runtime 29/30：唯一失败 `outbox.preflight` 为外部 `GITHUB_TOKEN` 401 失效，
  与本改动无关（其余 29 项含 eval 质量门全绿）。

### 影响面 / 回滚

- 只改生态图节点口径，不影响 App 运行时链路；回滚需还原 ecosystem.py 并回退版本。
