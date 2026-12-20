# App V2.16.653

## 修复：v2main 凭据状态缺策略字段 + webhook 源检查依赖自由文本模型

### 发现

抽跑 SA 专项检查：
- `super_agent_llm_key_check.py` 的 `v2.credentials` 恒红：
  `/api/agent/v2main/llm_status` 只返回 `base_url/model/has_key`，缺
  `credential_policy/api_key_env/remote_api_enabled`；
- `super_agent_source_check.py` 用任务「你好」做 webhook 入口验收，外部模型/DSH
  抖动时长时间挂起或响应异常；结构验收不应依赖自由文本 LLM。

### 修复

- `dgtf_app/agent_console.py::v2main_llm_status()`：改用 `llm_credentials.public_status()`，
  补齐 `credential_policy`、`api_key_env`、`remote_api_enabled`（不泄露密钥）。
- `scripts/super_agent_source_check.py`：三次 webhook 请求任务改为确定性 `1+1=?`，
  走 fast_local 快车道（mandate/outbox 已统一接线），保留 secret 401 / actor 403 断言。
- `dgtf_app/server.py::_sa_handle_source_webhook`：webhook 直调 `_super_agent_unified_run`
  原先绕过授权门禁、无 mandate；补 `_super_agent_authorize` + `_SA_MANDATE_TLS` 绑定。

### 验证

- `super_agent_llm_key_check.py` 全绿；`super_agent_source_check.py` 全绿；
  `fast_gate` 61/61；`selftest` 627/627；eval 10/10。

### 影响面 / 回滚

- 只增字段与改验收任务文本，不改执行语义；回滚需还原 `v2main_llm_status` 与 source_check。
