# 引擎可选外部综合 Flag（2026-11-05）

## 新增
- `--standalone-answer`：默认关；
- 开启后，保存前做一次真云外部综合；
- 答案写入 packed 的 `standalone_answer` 与 md 的「外部综合答案（不标 verified）」；
- 不改变 `answer_ready` / `verified`，只增加外部综合层；
- 失败不阻断主流程。

## 已验证
- 静态集成测试通过；
- 编译通过；
- 默认路径零行为差；
- 未做真云回归（避免额外花费）。

## 边界
- 不是 App 默认功能；
- 不解决未证前提；
- 不把外部综合冒充原生答案。

证据：scripts/test_standalone_engine_flag.py；dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.3.1.py。
