# Meta-DGTF App V2.16.611

## 内容

SA 分层能力方案「阶段二：上下文工程」落地。把上下文分成四层，项目红线 pin 死不参与压缩。

### 新增能力（`dgtf_engine/sa/context_budget.py`）

- **四层常量与顺序**：`L1_CONSTRAINT` / `L2_TASK` / `L3_HISTORY` / `L4_TOOL`，
  输出按 L1→L2→L3→L4 稳定排序，便于前缀缓存复用。
- **`make_layer()` / `pin_constraints()`**：L1 默认 pinned；文本含「红线/永不/不许/
  不得/必须/[PIN]」的条目自动 pin，即使它出现在 L3。
- **`compress_history()`**：只压 L3，早期轮次压成「决策:… | 结论:…」，最近 N 轮完整保留。
  压缩结果若丢掉决策或结论标记，`ok=False` 判红——判据有牙。
- **`build_layered_context()`**：拼装四层；`stats.l1_preserved` 校验所有 pinned 条目
  逐字出现在输出里。超 token 预算只标记 `over_budget`，**不静默截断 L1**。

### 判据

- `scripts/tests_context_layers.py`：20 项断言，零 LLM / 零服务 / 零外部依赖。
  核心验收：20 轮任务后第 1 轮的项目红线仍逐字存在，且 17 轮历史已被压缩。
- `fast_gate` 新增第 46 项 `context_layers`；A5f 数量 45→46；README/快照数字同步 46/46。

## 设计边界

- L4 工具结果仍由既有 `prune_messages()` 处理，本轮不重复实现。
- token 预算是观测指标，不是裁剪开关：宁可报超预算，也不丢红线。
- 与阶段一的关系：阶段一保证「改完能验证」，阶段二保证「跑 20 轮还记得红线」。

## 门禁

- `fast_gate` **46 / 46**
