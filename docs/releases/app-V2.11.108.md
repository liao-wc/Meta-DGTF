# App V2.11.108 发布说明

日期：2026-11-13
主题：大模型 API 密钥统一收口到 Super_Agent_API_KEY

## 改动

- 统一策略模块 `dgtf_app/llm_credentials.py` 继续作为唯一入口：
  `Super_Agent_API_KEY` → `DGTF_API_KEY` → `DEEPSEEK_API_KEY` → `OPENAI_API_KEY`，
  并把解析结果镜像到旧环境变量名，旧客户端无需改代码。
- `dgtf_config.yaml` 注释中的密钥优先级与设置方法改为 Super_Agent_API_KEY 优先，
  旧名标注为“仅兼容读取”。
- `dgtf_app/engine_runner.py` 的兜底分支（llm_credentials 不可用时的降级路径）
  改为先读 Super_Agent_API_KEY，再回落 DGTF_API_KEY；凭据来源同步上报。
- `dgtf_app/ai_dual_review.py` 文档说明同步为统一键名。
- 前端提示保持 Super_Agent_API_KEY（此前已统一）。

## 验证

- `python scripts/llm_credentials_check.py`：ok=true，policy=super_agent_key_only，
  key_source=Super_Agent_API_KEY，mismatched=[]，runtime_aliases_set=true。
- `python -m py_compile dgtf_app/engine_runner.py dgtf_app/ai_dual_review.py`：通过。

## 边界

- 旧名 DGTF_API_KEY 仍保留兼容读取与镜像写入，属受控兼容层；
  配置/UI 的默认引导文案已全部指向 Super_Agent_API_KEY。
