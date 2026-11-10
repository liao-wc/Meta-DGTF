# Super-Agent V2 独立主链

## 定位

Super-Agent 独立项目内的 V2 主链，不依赖、不导入 DGTF V2 生产主链。

## 合并来源

- A：Super-Agent 编排链（阶段 / 工具事件 / 最终答案 / 自动复核修复）
- B：DGTF V2 层链的结构经验（0/1/both/all / closure / 预算状态）
- 不导入 B 的生产引擎

## 模块

- meta_dgtf_agent/v2_mainchain.py
  - SuperAgentV2MainChain
  - LaneOutcome
  - review_is_negative
- meta_dgtf_agent/v2_chain_cli.py
  - python -m meta_dgtf_agent.v2_chain_cli 任务 --self-review

## 状态

created → layers → layer:0/1/both/all → synthesize → review → final → closed

## 快照

schema: meta_dgtf.super_agent.v2_mainchain.v1
包含 run_id / task / state / status / lanes / answer / review / closure / trace

## 边界

- 不 import dgtf_engine / dgtf_v2
- 不调用 Meta-DGTF-V2.4.1.py
- 不修改 B 生产主链
- 独立项目内开发

## 验证

- tests/test_v2_mainchain.py：6 PASS
  - 无复核
  - 负向→修复→通过
  - 修复上限阻断
  - 落盘
  - 负向标记
  - 无 B 依赖
