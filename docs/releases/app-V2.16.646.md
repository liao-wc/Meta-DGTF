# App V2.16.646

## 修复：注入信号检测器接线（消灭“定义了没人调”死代码）

### 背景

2.16.644 新增的 `detect_injection()` 当时只在单测里被调用，生产路径只包裹、不检测——
正是项目长期约定里明令禁止的「定义了没人调」反模式：判据全绿但能力没接线。

### 修复

- `dgtf_engine/sa/autonomous.py`：
  - 主工具循环与子 Agent 工具结果写入 messages 前，均调用 `_detect_injection(_tool_raw)`；
  - 仅当 `suspected=True` 时 emit `injection_signal` 事件（phase/tool/call_id/signals/score，
    **不含原文**），随 run timeline 自动进入 trace 的 `event.*` span；
  - 只标记不拦截，工具结果照常包裹并交给模型，由 system 规则约束模型忽略块内指令。
- `scripts/test_untrusted_content.py` 增 `wired_detector` 静态接线判据（14/14）。

### 验证

- `test_untrusted_content.py` 14/14；`fast_gate` 61/61；`selftest` 627/627；
  SA runtime 29/29；README/快照数字一致。

### 影响面 / 回滚

- 只增加事件与测试判据，不改包裹语义、工具返回或答案门禁；
  回滚需移除 `_detect_injection` 两处调用与 `injection_signal` emit，回退版本。
