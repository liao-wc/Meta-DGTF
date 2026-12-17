# App V2.16.647

## 迭代：知识治理排序接入 SA 检索层（时效 / 权威 / 去重）

### 背景（2026 前沿实践）

上下文工程的上限取决于知识是否「可检索、可版本化、可授权」。SA 的
`arch/retrieval.py::_local_knowledge()` 原先只按时间取最后 300 条再做关键词命中，
没有去重、时效与来源权威排序：旧说法与新说法同时进上下文时会污染答案。

### 修复

- 新增 `dgtf_engine/sa/knowledge_governance.py`：
  - `govern(rows, max_age_days=90, limit=300)`：canonical URL（去 utm/ref 追踪参数）、
    标题、正文指纹三维去重（每组保留最新），按「新鲜 → 权威 → 时间」排序；
    stale/无时间戳排最后，**不删原文**（历史仍可追溯）；
  - `normalize()` 附 `_governance` provenance（entry_id、age_days、authority、
    domain、status），官方/一手域名（DeepSeek/OpenAI/Anthropic/Google/Microsoft/
    Python/MDN/arXiv 等）权威级 2，其余 1；
  - `snapshot(root)` 写 `docs/reports/knowledge_governance_latest.json`
    （total / governed / duplicates_removed / status_counts / top_domains）。
- `dgtf_engine/sa/arch/retrieval.py::_local_knowledge()` 检索前统一 `govern(...)`；
  治理层不可用时自动退回原读取口径，不打断检索链路；
- `scripts/test_sa_architecture_contract.py` 白名单登记 `dgtf_engine.sa.knowledge_governance`
  （新增同级依赖必须显式登记，架构门禁因此变绿）。
- 判据 `scripts/test_knowledge_governance.py` 10/10（去重、新鲜优先、stale 排尾、
  权威分级、不修改原行、canonical URL、快照、检索接线静态判据）。

### 验证

- 真实知识库快照：189 条 → governed 189、duplicates 0、fresh 175、unknown_age 14；
- `fast_gate` 61/61；`selftest` 627/627；SA runtime 29/29；README/快照数字一致。

### 影响面 / 回滚

- 只改检索排序与附带 provenance 元数据，不改知识库文件、不删条目；
  回滚：移除 `knowledge_governance.py` 与 retrieval 的 govern 接线，回退版本。
