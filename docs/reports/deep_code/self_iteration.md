# 底层原理深读：self_iteration

- 文件：dgtf_super_agent/src/self_iteration.py
- 行数：266
- 角色：受控自我修改：worktree→测试→审批→合并/回滚；保护敏感路径

## 关键符号

- def _now()
- def _ensure(root)
- def _path(root, iid)
- def _load(root, iid)
- def _save(root, rec)
- def _run(root, cmd, timeout)
- def _safe_rel(rel)
- def _apply_change(work, ch)
- def propose(root, hypothesis, changes, test_cmd, label)
- def decide(root, iteration_id, approve, decided_by)
- def rollback(root, iteration_id)
- def list_iterations(root, limit)

## 调用关系

- _now → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- _ensure → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- _path → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- _load → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- _save → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- _run → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- _safe_rel → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- _apply_change → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- propose → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- decide → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- rollback → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run
- list_iterations → ApprovalStore, Path, ValueError, WorktreeManager, _budget_consume, _ensure, _load, _now, _path, _run

## 状态与 IO

- dgtf_memory"
- dgtf_memory/.access_token",
- 读写信号：Path(、json.dump、json.loads、os.replace、subprocess、write_text

## 安全/恢复点

- Approval
- approval
- budget
- rollback
- safety

## 不变量

- 主分支只经人工批准合并
- 敏感文件禁止自动改
- 回滚使用 git revert -m 1

## 深读问题

- 主调用链如何从入口走到状态写入？
- 它读写哪些持久状态？
- 哪些地方做审批/安全/恢复保护？
- 哪些不变量必须一直成立？
- 它失败时如何回滚或留下证据？

## 验证

- py_compile：PASS
- 边界：只读 AST/静态分析；未执行项目业务代码。