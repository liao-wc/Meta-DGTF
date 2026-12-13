# dgtf_runtime（原型）

DGTF 的 **engine-only** 可复用内核原型：只依赖 Python 标准库，不含 App、本地模型、Super Agent、检索与缓存。

> 状态：**原型/设计验证**，不接入生产引擎。生产仍走 `dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py`。

## 它是什么

四个钩子 + 一个循环：

| 钩子 | 对应旧符号 | 对应层 | 职责 |
|---|---|---|---|
| `potential` | `0` | 修行 | 摊开方面，产出 `aspects` |
| `converge`（stage=1） | `1` | 研究 | 三态答案 + coverage + citations |
| `tension` | `&` | 对撞 | claims / defeated / undecided / score |
| `converge`（stage=all） | `(all)` | 元 | 闭合包 decision/actions/not_do/residual_risks/provenance/confidence |
| `rollback` | `...` | 任意 | 本步失败时回到快照并留痕 |

## 跑测试

```bash
python -m pytest packages/dgtf_runtime/tests -q
python packages/dgtf_runtime/examples/minimal.py
```

## 边界

- 允许依赖：Python 3.13 标准库。
- 禁止导入：`dgtf_app`、`dgtf_engine`、`dgtf_super_agent`、`dgtf_local_llm`、`openai`、`requests`、`httpx`、`yaml`、`jieba`（有 AST 判据）。
- 不读 `.env`、不写文件、不发网络；LLM 由 `adapters/openai_compat.py` 或调用方注入。

详细契约见 `docs/plans/20261214_dgtf_alignment/B_api_contract.md`。
