# B · `dgtf_runtime` API 契约

- 日期：2026-12-14
- 版本：`dgtf.runtime.v1`（原型 0.1.0）
- 实现：`packages/dgtf_runtime/runtime.py`、`hooks.py`
- 原则：**结构上切断“记忆/调度污染答案”**；钩子只交契约产物，不交自由文本

## 1. `DGTFRuntime.run(question, config)`

### 输入

| 字段 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `question` | `str` | 必填 | 空串由调用方拒绝（原型不校验，引擎侧已有空题拒绝） |
| `config.route` | `list[str]` | `["0","1","both","all"]` | 只接受四个层 id；未知项直接丢弃 |
| `config.max_calls` | `int` | `8` | 钩子调用上限；超限返回 `budget_exhausted` |
| `config.retry_on_error` | `int` | `0` | 由 `DGTFRuntime(retry_max=…)` 构造参数控制 |

### 输出（`RunResult.to_dict()`）

```json
{
  "schema": "dgtf.runtime.v1",
  "ok": true,
  "question": "…",
  "route": ["0", "1", "both", "all"],
  "artifacts": { "0": {...}, "1": {...}, "both": {...}, "all": {...} },
  "closure": { "decision": "…", "actions": [...], "not_do": [...],
               "residual_risks": [...], "provenance": [...],
               "confidence": 0.7 },
  "usage": { "calls": 4, "wall_sec": 0.001, "stages": ["0","1","both","all"] },
  "checkpoints": [ {"stage": "0", "attempt": 1, "keys": []}, … ],
  "trace": [ {"stage": "0", "action": "done", "attempt": 1}, … ],
  "errors": []
}
```

不变式：

- `ok=true` ⇔ `errors` 为空，且 `route` 含 `all` 时 `closure` 非空；
- 任一阶段失败 ⇒ `ok=false`、`errors` 至少 1 条、**不返回半成品 closure**；
- `artifacts` 只含已通过校验的阶段；
- `trace` 的动作只允许 `done / rollback / retry`。

## 2. 四个钩子

统一签名：`hook(ctx: HookContext, **upstream) -> dict`。
`ctx` 只读：`question / stage / attempt / config`。
钩子抛任何异常 ⇒ 视为失败（不是“返回空 dict”）。

### 2.1 `potential(ctx)` — 0 层

| 项 | 契约 |
|---|---|
| 输入 | 无 |
| 必填输出 | `aspects: list[str]`，非空 |
| 可选输出 | `suspensions: list`、`probe_queue: list`、`novelty_curve: list` |
| 禁止输出 | `answer`、`decision`、`closure`、`final_claim` |
| 失败语义 | 空 aspects ⇒ `RuntimeContractError`；抛异常 ⇒ 回滚 |

### 2.2 `converge(ctx, aspects=…)` — 1 层（`ctx.stage == "1"`）

| 项 | 契约 |
|---|---|
| 输入 | `aspects` |
| 必填输出 | `answers: list[dict]`、`coverage: float ∈ [0,1]` |
| 每个 answer | 必填 `label ∈ {decidable, partial, undecidable}`；`decidable` 必带非空 `citations` |
| 可选输出 | `abstentions`、`debt_set` |
| 禁止输出 | `closure`、`action_plan`、`final_decision`、编造引用 |
| 失败语义 | answers 非列表 / 非法 label / decidable 无 citation / coverage 越界 ⇒ 拒绝；空 answers = 全弃权，合法 |

### 2.3 `tension(ctx, aspects, answers, coverage)` — both 层

| 项 | 契约 |
|---|---|
| 输入 | `aspects`、`answers`、`coverage` |
| 必填输出 | `claims: list`、`defeated: list`、`undecided: list`、`score: float ∈ [0,1]` |
| 可选输出 | `synthesis: str`、`conflict_resolution: str` |
| 语义 | `defeated` 与 `undecided` **必须并存**；不要求消解，不删败方 |
| 禁止输出 | `final_decision`、`action_plan`、`forced_winner` |
| 失败语义 | 缺任一字段 / score 越界 ⇒ 拒绝 |

> `score` 是本方案新增的唯一字段：把旧框架的“张力强度/势能”显式化（见 D 任务）。它是**调度信号**，不是答案内容。

### 2.4 `converge(ctx, … )` — all 层（`ctx.stage == "all"`）

| 项 | 契约 |
|---|---|
| 输入 | `aspects / answers / coverage / claims / defeated / undecided / tension_score / synthesis` |
| 必填输出 | `decision`、`actions`、`not_do`、`residual_risks`、`provenance`、`confidence` |
| 每个 action | 必填 `owner / deadline / acceptance / rollback` |
| 语义 | 缺项写 `undecided`，不补空话；**不重写前层文本** |
| 禁止输出 | `new_content`、`rewrite_layers`、`delete_flags`、`fabricate_closure` |
| 失败语义 | 空 actions / 缺 not_do / 缺 provenance / action 四件套不全 ⇒ 拒绝 |

### 2.5 `rollback(ctx)`

| 项 | 契约 |
|---|---|
| 输入 | `ctx`（含失败阶段与 attempt） |
| 输出 | `{"restored": bool, "why": str}`；实现可附加字段 |
| 默认 | `{"restored": true, "why": "noop"}` |
| 语义 | **只回退到本步之前的快照**；不修改前层产物；不删 trace |
| 幂等 | 同一 `(stage, attempt)` 重复调用不得产生第二份产物 |
| 失败 | rollback 自身抛异常 ⇒ 记录 `restored=false`，仍按快照恢复 |

## 3. 适配器契约（`adapters/openai_compat.py`）

```python
llm = make_llm(model, base_url=..., api_key=..., timeout=60.0,
               extra_headers=None)
text = llm(system, user, temperature=0.6, max_tokens=1024, json_mode=False)
```

| 项 | 契约 |
|---|---|
| 依赖 | `urllib` 标准库；不 import `openai` SDK |
| 请求 | `POST {base_url}/chat/completions`，OpenAI 兼容 body |
| 返回 | `choices[0].message.content` 字符串 |
| 错误 | 抛 `LLMError`；消息中密钥被替换为 `***` |
| 日志 | 不打印请求体/密钥；不落地 |
| 重试 | 适配器不自动重试（由 runtime 的 `retry_max` 决定） |

## 4. 与 V2 引擎的 adapter 边界

```text
V2 引擎（Meta-DGTF-V2.4.6.py + dgtf_v2/*）
        │  只允许单向调用
        ▼
packages/dgtf_runtime（四个钩子 + validate_stage）
        ✗  禁止反向 import：dgtf_app / dgtf_engine / dgtf_super_agent /
           dgtf_local_llm / local_model / openai / requests / httpx
```

判据：`test_runtime_imports_only_stdlib` 用 AST 扫描 `runtime.py`/`hooks.py`/`__init__.py`，出现禁止模块即失败。

## 5. 版本与兼容

- `SCHEMA = "dgtf.runtime.v1"`；新增字段向后兼容，**删除/改名必须升 v2**。
- 钩子实现可以返回额外字段（如 `suspensions`），runtime 原样保存，不校验未知字段。
- `validate_stage` 是公开函数，供 P1 影子回放直接复用。

## 6. 明确不承诺的事

- 不承诺与引擎的 prompt 一致（runtime 不做 prompt）；
- 不承诺 token 级回滚（只做层级快照）；
- 不承诺多轮对话（`multi_turn` 仍由引擎负责）；
- 不承诺预算核算与引擎一致（`usage.calls` 只数钩子调用）。
