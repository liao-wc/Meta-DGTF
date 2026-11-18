# App V2.15.5（2026-11-18）

## 可选后端进入 native 默认大脑
- sa_core 无 key / 主答案失败 / native 失败时走 backend_dispatch 链。
- 新增 dgtf_native/optional_backend.py：OptionalBackendLayerExecutor 按状态
  选择 primary 或 DSH/WorkBuddy/网页版/远端/本地。
- 无 LLM 时 native 四层仍闭合：1/both/all 由可选后端生成契约合法结果，
  0 层使用 ReferenceExecutor，不伪造 aspect_map。
- optional_native_layers 可审计实际使用了哪些层/后端。
- App 透传 native_backend_policy / optional_backends。

## 修复
- 可选后端 all 层 provenance 为空导致 fallback 回 primary 卡住，已修复。

## 验证
- SA 全量单测 333/333 PASS（skipped=1）
- fast_gate 37/0
- perf_sa_gate 6/6
- App 2.15.5
