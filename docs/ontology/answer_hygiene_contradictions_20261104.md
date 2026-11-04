# 卫生门纳入自相矛盾（2026-11-04）

`answer_hygiene.scan/guard` 新增矛盾模式：
- clean=True vs closure_gap/有缺口/遗留；
- 达标层 4/4 vs 缺口/gaps。

任一命中：
- `clean=false`；
- guard 强制 `answer_ready=False`；
- reason=答案卫生未过。

单测：合成“clean=True + 4/4 + 缺口”文本被 guard 压成 false。

## 边界
- 启发式；
- 仍无真实引擎跑样本；
- 只阻断，不修复。
