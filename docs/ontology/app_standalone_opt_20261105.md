# App 侧外部综合 opt-in（2026-11-05）

## 新增
- `engine_runner._BOOL_FLAGS` 增加 `standalone_answer -> --standalone-answer`；
- 加入 `_GATED_FLAGS`：旧引擎无该 flag 时不透传；
- 默认不传，零行为差；
- 仅当 API opts 显式 `standalone_answer=true` 时才透传。

## 边界
- 没有 App UI 开关；
- 没有默认开启；
- 仍会真云花费；
- 不改变 answer_ready/verified。

证据：scripts/test_app_standalone_opt.py。
