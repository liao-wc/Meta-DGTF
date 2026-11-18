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


## 追加：加进 native 层执行面

新增 dgtf_native/optional_backend.py 的 OptionalBackendLayerExecutor：

- native 的四层仍然由 LayerScheduler/JumpStack 控制；
- 每个层执行前根据状态选择 primary 还是可选后端；
- 状态判据：
  - native_backend_policy=off：从不使用
  - on/always：eligible 层直接使用
  - auto（默认）：primary 没有 LLM、primary 本层失败、显式
    prefer_backend/backend、或 native_backend_first 时使用
- 可选后端答案被转换成契约合法的 LayerResult：
  - 1 层：answer_set(partial) + coverage
  - both 层：synthesis + argument_graph(defeated/undecided)
  - all 层：decision/actions/not_do/residual_risks/provenance
  - 0 层不用可选后端（不会伪造 aspect_map；无 LLM 时用 ReferenceExecutor）
- 同一问题只调用一次后端，后续层复用缓存答案。
- 最终 meta.optional_native_layers 记录实际使用层与后端。

验证：
- 无 LLM、cap=tools、registry=stub：
  - native_control=layer_scheduler
  - optional_native_layers 含 1/all
  - answer 来自可选后端
- 全量 SA 单测通过（见本轮最终数字）。

App 透传：native_backend_policy 与 optional_backends 已加入统一入口 ctx。


## 追加：主 LLM 正常但能力不够时的质量升级

此前可选后端只在“无 LLM / 主答案抛错 / native 失败”时兜底；
主 LLM 返回“我无法访问/没有权限/没有工具”这类可用但能力不足的答案时
不会升级。现在增加 quality escalation：

- _capability_insufficient(task, answer, tools, ctx)
  - 空/过短答案
  - 拒绝类措辞（无法访问/没有权限/没有工具/不能执行/做不到/I can't 等）
  - needs_tools(task) 为真但 tools=0（要动手却没工具证据）
- answer / fast_tool / native 成功但能力不足 → _quality_fallback
- 质量升级时 exclude_backends 加上 remote，避免同一远端 API 再答一遍
- 结果 meta.quality_escalation=true，可选链/后端可审计
- 若可选链也没有可用后端，保留原答案，不伪装成功

验证：
- 主 LLM 拒绝 + stub 可选后端 → 返回可选答案，quality_escalation=true
- 主 LLM 正常好答案 → 不调用可选后端
