# B · 最小示例与 mock 测试计划

- 日期：2026-12-14
- 目标：让外部用户**不装 openai、不配密钥、不跑本地模型**就能看到四层契约跑通
- 现状：已实现并通过（`12 passed`，示例退出码 0）

## 1. 示例：`packages/dgtf_runtime/examples/minimal.py`

### 运行

```bash
python packages/dgtf_runtime/examples/minimal.py
```

### 它做的事

| 阶段 | 钩子 | 返回 |
|---|---|---|
| 0 | `potential` | `aspects = ["成本","质量","可维护性"]` |
| 1 | `converge(stage="1")` | 1 条 decidable（带 citation）+ 1 条 undecidable；coverage 0.5 |
| both | `tension` | 1 条 defeated、1 条 undecided、`score=0.62`、synthesis |
| all | `converge(stage="all")` | 决策 + 动作（owner/deadline/acceptance/rollback）+ not_do + residual_risks + provenance + confidence |
| 任意 | `rollback` | 默认 noop；示例中 `retry_max=1` 演示可重试 |

### 输出（节选，已验证）

```json
{
  "schema": "dgtf.runtime.v1",
  "ok": true,
  "route": ["0", "1", "both", "all"],
  "usage": {"calls": 4, "stages": ["0", "1", "both", "all"]},
  "trace": [{"stage": "0", "action": "done", "attempt": 1}, ...],
  "errors": []
}
```

## 2. mock 测试计划（已落地 13 项）

| # | 判据 | 断言 | 对应契约 |
|---|---|---|---|
| 1 | `test_happy_path_runs_four_stages` | 四层全跑、`ok=true`、calls=4、trace 四个 done | §1 不变式 |
| 2 | `test_empty_aspects_rejected` | 空 aspects → `ok=false`，错误含 `aspects` | F5 / 0 层 |
| 3 | `test_decidable_requires_citations` | decidable 无 citation → 拒绝 | F3 / 1 层 |
| 4 | `test_closure_requires_not_do` | all 缺 not_do → 拒绝 | F2 / all 层 |
| 5 | `test_both_score_range` | score=1.5 → 拒绝 | F4 + 张力强度 |
| 6 | `test_rollback_then_retry_is_idempotent` | 失败→rollback→retry→done；产物不重复 | `...` / 回滚 |
| 7 | `test_rollback_exhausted_returns_no_partial_closure` | 重试耗尽 → 无 closure、无 both 产物 | 失败语义 |
| 8 | `test_route_subset_has_no_closure` | 只跑 0/1 → closure 为空、ok=true | route 子集 |
| 9 | `test_budget_exhausted_is_explicit` | max_calls=2 → `budget_exhausted` | 预算 |
| 10 | `test_runtime_imports_only_stdlib` | AST 扫描禁止依赖 | 依赖边界 |
| 11 | `test_validate_stage_is_public_and_strict` | 公开函数可直接用 | P1 影子回放 |
| 12 | `test_adapter_redacts_key` | 密钥被替换为 `***` | 安全 |
| 13 | `test_empty_answers_allowed_for_abstain` | 空 answers = 全弃权，允许 | F3 三态 |

### 运行方式

```bash
python -m pytest packages/dgtf_runtime/tests -q
# 13 passed
```

**不依赖**：网络、API Key、`.env`、本地模型、App server。

## 3. 接真实 LLM 的方式（不在测试里做）

```python
from dgtf_runtime import DGTFRuntime
from dgtf_runtime.adapters import make_llm

llm = make_llm("deepseek-chat", base_url="https://api.deepseek.com/v1",
               api_key=os.environ["DGTF_API_KEY"])

def potential(ctx, **_):
    text = llm("你是 0 层修行者，只摊开方面，不给答案。",
               ctx.question, json_mode=True)
    return json.loads(text)

rt = DGTFRuntime({"potential": potential, "converge": converge,
                  "tension": tension})
```

约束：

- 示例不内置真实调用，避免 CI 花钱/泄密；
- 若要跑真实链路，放 `examples/real_llm.py` 并标注“需要自备 key，默认不执行”；
- 任何真实调用不得写进 `tests/`（CI 无密钥）。

## 4. 后续（P1）要补的判据

| 判据 | 做法 | 通过线 |
|---|---|---|
| 与 `contracts.py` 等价 | 用 20 份真实 `packed` 的 view 构造 `LayerResult`，两边分别 `validate_result` / `validate_stage` | 判决一致 20/20 |
| 分层最小样例 | 每层一个“合法/非法”fixture | 8/8 |
| 回滚幂等（真实规模） | 同一 packed 重放 3 次 | 产物 hash 相同 |
| 性能 | 单次 `run`（纯函数钩子） | < 50 ms |

## 5. 成本控制

- P0/P1 全部 mock：**0 元**；
- P2 的 A/B 用本地模型（8080）或 `temp=0` 固定解码，避免重复计费；
- 任何需要云 API 的验证，单独出 `docs/plans/.../B_cost_note.md`，不混进门禁。
