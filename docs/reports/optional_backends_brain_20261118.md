# 可选后端参与默认大脑（2026-11-18）

## 目标

此前默认 full autonomy 走 sa_core，只用远端 LLM；DSH / WorkBuddy /
DeepSeek 网页版 / 本地 / mission 等可选后端只在旧的 backend_chain 路径
或显式 executor 中参与。本次让它们进入 sa_core 默认大脑。

## 实现

1. pipeline 把 backend registry 注入引擎 ctx：
   - 位置：dgtf_super_agent/src/dgtf_arch/pipeline.py
   - ctx.backend_registry = registry

2. sa_core 新增可选后端兜底：
   - _backends_enabled(c)：默认开启，dry_run 强制关闭
   - _run_backend_answer(task, c, emit)：调用 backend_dispatch.plan + dispatch，
     按质量/成本/可用性选择 DSH、WorkBuddy、DeepSeek 网页版、远端、本地
   - 触发条件：
     a. 没有主 LLM（无 key）→ 直接走可选后端
     b. answer 模式主答案失败 → 可选后端兜底
     c. fast_tool 失败 → 可选后端兜底
     d. native 失败 → 可选后端兜底

3. 主 LLM 成功时不额外调用可选后端，避免无意义费用；可选后端是
   “参与默认大脑的备用/降级大脑”，不是每次都并行烧钱。

## 结果元数据

可选后端返回的 engine result：

- name = sa_core
- meta.optional_backends = true
- meta.optional_backend_chain = 实际链
- meta.optional_backend = 实际成功的后端
- meta.engine_intent = backend_chain
- fallback_from = sa_core

pipeline 的 L6/L7 就能按 backend_chain intent 做确定性复核、审计。

## 验证

- 新增 test_sa_core 3 项：
  - 无 LLM 时使用可选后端
  - 主 LLM 失败时回退可选后端
  - 主 LLM 成功时不调用可选后端
- 相关单测：7/7 PASS
- 全量 SA 单测：待本轮最终跑
- fast_gate：待本轮最终跑

## 边界

- 主 LLM 可用且成功时，可选后端不参与当前这轮回答；这是成本/延迟取舍。
- 可选后端链由 backend_dispatch 的 quality/cost/availability 排序决定；
  默认 remote quality 5 仍优先，DSH/WorkBuddy quality 4 在其后。
- dry_run 不调用任何外部后端。
