# Super Agent 单密钥收口与 App 2.11.108 验证

日期：2026-11-13

## 单密钥收口

- 提交：0f6d36d feat(key): 2.11.108 大模型API密钥统一收口到 Super_Agent_API_KEY
- 配置默认：dgtf_config.yaml 的 api_key_env 为 Super_Agent_API_KEY
- 代码优先级：Super_Agent_API_KEY > Super-Agent_API_KEY > DGTF_API_KEY > DEEPSEEK_API_KEY > OPENAI_API_KEY
- 旧名只作兼容读取，由 dgtf_app/llm_credentials.py 统一镜像。

## 验证

- super_agent_llm_key_check：PASS
- App 2.11.108 / Engine 2.4.1 / health ok=true
- 8765 单监听
- 单实例锁此前已实测：第二个进程退出码 2

## 发布门禁

- V2 tests：79 / 79 PASS
- fast_gate：32 / 32 PASS
- 发布流程门：30 PASS / 5 FAIL

剩余 5 项：

- acceptance 的 replay_guard / process_gate_guard 数据质量守卫失败
- probe 证据旧（版本 V2.3.1）
- fidelity 证据过期约 98h
- 真跑质量门 answer_quality=unverified

## 结论

大模型 API 服务已统一收口到 Super Agent 的 KEY；App 已运行 2.11.108。
生产发布闭环仍差真实运行质量、probe/fidelity 证据刷新与最终 acceptance。
