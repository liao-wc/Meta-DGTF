# 底层原理深读：goal_store

- 文件：dgtf_super_agent/src/autonomy/goal_store.py
- 行数：298
- 角色：目标账本：持久目标、状态迁移、owner/heartbeat/lease、stale 恢复与证据

## 关键符号

- class GoalStore：
  - __init__()
  - _load()
  - _save()
  - reload()
  - goals()
  - get()
  - add()
  - next_ready()
  - start()
  - finish()
- def _pid_alive(pid)
- def _now()
- def _atomic_write(path, data)
- def seed_phases(store)：Seed the four autonomy phases once per store.

## 调用关系

- _pid_alive → CloseHandle, OpenProcess, Path, RLock, ValueError, _atomic_write, _load, _now, _save, add
- _now → CloseHandle, OpenProcess, Path, RLock, ValueError, _atomic_write, _load, _now, _save, add
- _atomic_write → CloseHandle, OpenProcess, Path, RLock, ValueError, _atomic_write, _load, _now, _save, add
- seed_phases → CloseHandle, OpenProcess, Path, RLock, ValueError, _atomic_write, _load, _now, _save, add
- GoalStore → CloseHandle, OpenProcess, Path, RLock, ValueError, _atomic_write, _load, _now, _save, add

## 状态与 IO

- dgtf_memory"
- 读写信号：Path(、json.dump、json.loads、os.replace、write_text

## 安全/恢复点

- heartbeat
- lease
- rollback
- stale
- verif

## 不变量

- 状态迁移原子写
- owner_pid/heartbeat 用于 stale 判定
- 失败保留 last_error/证据，不静默删除

## 深读问题

- 这个模块的核心类/对象是什么？
- 主调用链如何从入口走到状态写入？
- 它读写哪些持久状态？
- 哪些地方做审批/安全/恢复保护？
- 哪些不变量必须一直成立？
- 它失败时如何回滚或留下证据？

## 验证

- py_compile：PASS
- 边界：只读 AST/静态分析；未执行项目业务代码。