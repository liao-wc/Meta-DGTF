# B · 依赖边界

- 日期：2026-12-14
- 目的：证明 `dgtf_runtime` 可以独立存在，并给出可执行的边界判据
- 结论：**边界是画得出来的**，因为契约层（`contracts.py` / `layers_*.py`）本来就是纯逻辑；真正重的依赖集中在单文件引擎与产品层。

## 1. 允许 / 禁止

| 类别 | 允许 | 禁止 |
|---|---|---|
| Python | 3.13 标准库（`json`、`urllib`、`dataclasses`、`typing`、`copy`、`time`） | 任何第三方包（P0 阶段） |
| 仓库内 | 无（P0 自包含） | `dgtf_app`、`dgtf_engine`、`dgtf_super_agent`、`dgtf_local_llm`、`local_model` |
| 网络 | `adapters/openai_compat.py` 由调用方显式使用 | runtime/hooks 主动联网 |
| 配置 | `config` 参数显式传入 | 读 `.env`、`dgtf_config*.yaml`、环境变量 |
| 文件 | 无 | 写 `outputs/`、`dgtf_memory/`、`docs/` |
| 密钥 | 只在请求头 | 日志、异常、trace、返回体 |

## 2. 现状证据

```text
# 引擎把第三方依赖放在模块顶层（import 即需要装齐）
$ rg -n "^\s*(import|from)\s+(openai|dotenv|yaml|jieba)" dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.6.py
85:import openai
88:    from dotenv import load_dotenv
94:    import yaml
100:    import jieba

# dgtf_v2 里也有直接依赖 openai 的模块（不在 runtime 范围内）
$ rg -n "import openai|from openai import" dgtf_engine/dgtf_v2 --glob '*.py' --glob '!engine/**'
answer_at_stop.py:173
choice_solver.py:42
external_pipeline.py:53
external_pipeline.py:218

# 契约层是纯的
$ head -7 dgtf_engine/dgtf_v2/contracts.py
"""V2 层契约：…
这是 V2 三平面架构里「执行面」的接口定义。它不依赖 LLM，也不改 V1 引擎；
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
```

## 3. 判据（已落地）

`packages/dgtf_runtime/tests/test_runtime.py::test_runtime_imports_only_stdlib`：

```python
forbidden = ("dgtf_app", "dgtf_engine", "dgtf_super_agent",
             "dgtf_local_llm", "local_model", "openai", "requests",
             "httpx", "yaml", "jieba")
for name in ("runtime.py", "hooks.py", "__init__.py"):
    tree = ast.parse((PKG / name).read_text(encoding="utf-8"))
    # 收集 Import / ImportFrom，逐个断言不以 forbidden 开头
```

结果：`12 passed`，该判据通过。

### 为什么用 AST 而不是 `pip check`

`pip check` 只看已安装包冲突，看不到“源码里 import 了谁”；AST 判据能在**没装依赖**的机器上直接失败，正好对应 engine-only 包的使用场景。

## 4. 未来的边界（P2/P3）

| 阶段 | runtime 可以 import | 说明 |
|---|---|---|
| P0（现在） | 无仓库内模块 | 自包含原型 |
| P2 | `dgtf_v2.contracts`（只读，纯标准库） | 复用 `LAYER_CONTRACTS` / `validate_result`，避免二次实现 |
| P3 | 无 | 反向：引擎通过适配器调用 runtime |

**永久禁止**：runtime → `dgtf_app` / `dgtf_local_llm` / `dgtf_super_agent` / `local_model`。
理由：这四者任意一个都会把“本地模型环境、Web 服务、SA 编排”拖进 engine-only 包，直接毁掉可复用性。

## 5. 包体预算

| 文件 | 行数（约） | 说明 |
|---|---|---|
| `runtime.py` | 260 | 循环/校验/回滚/结果 |
| `hooks.py` | 55 | 协议与上下文 |
| `__init__.py` | 35 | 导出 |
| `adapters/openai_compat.py` | 110 | 可选适配器 |
| `tests/test_runtime.py` | 190 | 12 项判据 |
| 合计 | **≈650 行** | 对比引擎 36,560 行 |

> 这个比例就是拆包的意义：外部用户不需要理解 1.87 MB 的单文件，也能用上四层契约。

## 6. 边界被破坏时的症状

| 症状 | 说明 | 处置 |
|---|---|---|
| `import dgtf_runtime` 需要先装 `openai`/`jieba` | 有人在 runtime 里 import 了引擎 | AST 判据失败；拒绝合入 |
| 测试需要起 8772/8773 服务 | 适配器被默认启用 | 适配器必须显式传 `llm=` |
| `run()` 读到 `.env` | 隐式配置 | 只接受 `config` 入参 |
| 结果里出现答案之外的“记忆内容” | 违反 EML 红线 | `tension`/`potential` 产物只允许结构化字段 |
