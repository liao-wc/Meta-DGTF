# App V2.16.656

## 修复：outbox preflight 把可选外部通道 401 当成整体失败

### 背景

`GITHUB_TOKEN` 过期返回 401 后，`/api/super_agent/outbox/preflight` 的 `ok=false`，
连带 `super_agent_runtime_check` 一直 29/30（唯一红）。但 outbox 的核心交付
（file 通道 + App 收据）完全正常，失败的是可选外部通道凭据。

### 修复

- `dgtf_app/server.py::_outbox_preflight()`：
  - `ok` = 核心就绪：file 通道全部 ok 且至少一个 enabled 通道 ok；
  - 新增 `all_ok`（严格全通道）与 `failed_channels`（失败通道名清单），
    外部通道 401 仍如实可见、可告警，不再把核心 outbox 判死。

### 验证

- `super_agent_outbox_preflight_check.py` 全绿；`super_agent_runtime_check.py`
  **30/30**（outbox.preflight 通过，detail 仍列出 `failed_channels:["github"]`）；
- `fast_gate` 61/61；`selftest` 627/627；eval 10/10。

### 影响面 / 回滚

- 仅调整 preflight 汇总字段与 ok 语义，不改实际投递；回滚需还原 return 块并回退版本。
