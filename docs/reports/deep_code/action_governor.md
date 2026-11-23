# 底层原理深读：action_governor

- 文件：dgtf_super_agent/src/dgtf_arch/action_governor.py
- 行数：895
- 角色：执行体：工具注册、计划/风险分类、审批/审计、shell/文件/桌面/HTTP 执行

## 关键符号

- def _audit(row)
- def _res(ok, answer, evidence, stop, changed, meta)
- def _safe_args(tool, args)
- def classify(tool, args, task)
- def fast_plan(task)：确定性快路径：常见自然语言直接映射工具，避免 LLM 误选 + 降低延迟。
- def plan_action(task, ctx)：LLM 只输出严格 JSON 提议；失败返回 (None, error)。
- def _exec(tool, args, ctx, approved)
- def _pending_path(aid)
- def verify_audit()：校验审计哈希链是否完整（任何删改/断链都能发现）。
- def handle(task, ctx)：返回引擎结果；None = 不接管（交回普通对话）。

## 调用关系

- _audit → JSONDecoder, OpenAICompatibleClient, Path, Request, _audit, _pending_path, _res, _safe_args, any, append
- _res → JSONDecoder, OpenAICompatibleClient, Path, Request, _audit, _pending_path, _res, _safe_args, any, append
- _safe_args → JSONDecoder, OpenAICompatibleClient, Path, Request, _audit, _pending_path, _res, _safe_args, any, append
- classify → JSONDecoder, OpenAICompatibleClient, Path, Request, _audit, _pending_path, _res, _safe_args, any, append
- fast_plan → JSONDecoder, OpenAICompatibleClient, Path, Request, _audit, _pending_path, _res, _safe_args, any, append
- plan_action → JSONDecoder, OpenAICompatibleClient, Path, Request, _audit, _pending_path, _res, _safe_args, any, append
- _exec → JSONDecoder, OpenAICompatibleClient, Path, Request, _audit, _pending_path, _res, _safe_args, any, append
- _pending_path → JSONDecoder, OpenAICompatibleClient, Path, Request, _audit, _pending_path, _res, _safe_args, any, append
- verify_audit → JSONDecoder, OpenAICompatibleClient, Path, Request, _audit, _pending_path, _res, _safe_args, any, append
- handle → JSONDecoder, OpenAICompatibleClient, Path, Request, _audit, _pending_path, _res, _safe_args, any, append

## 状态与 IO

- dgtf_memory"
- 读写信号：Path(、json.dump、json.loads、open(、subprocess、urllib.、write_text

## 安全/恢复点

- approval
- verif

## 不变量

- 执行前 plan/approval/audit
- 工具参数安全裁剪
- 破坏性动作需审批

## 深读问题

- 主调用链如何从入口走到状态写入？
- 它读写哪些持久状态？
- 哪些地方做审批/安全/恢复保护？
- 哪些不变量必须一直成立？
- 它失败时如何回滚或留下证据？

## 验证

- py_compile：PASS
- 边界：只读 AST/静态分析；未执行项目业务代码。