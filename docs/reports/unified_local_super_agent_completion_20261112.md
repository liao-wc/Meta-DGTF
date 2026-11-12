# 统一本地 Super Agent 完成验收

日期：2026-11-12

## 目标

直到统一由本地自主 Super Agent 通过对话调度能够完成各种任务为止。

## 已完成能力

| 能力 | 状态 |
|---|---|
| 本地会话统一入口 | 完成 |
| 本地快答 / DSH 执行自动路由 | 完成 |
| 显式路由前缀（#local / #dsh） | 完成 |
| 独立 DSH 执行会话 | 完成 |
| 独立会话自动开启 danger-full-access | 完成 |
| 异步提交与进度轮询 | 完成 |
| 同一本地会话多任务排队 | 完成 |
| 全局并发槽位与运行时配置 | 完成 |
| 任务取消 | 完成 |
| 中断检测 | 完成 |
| 普通重试 / 新会话重试 | 完成 |
| 本地历史与执行步骤展示 | 完成 |
| 运行/排队任务列表 | 完成 |
| 已完成绑定清理 | 完成 |
| 独立执行会话从 DSH 历史去重 | 完成 |
| 子会话登记备份与自动恢复 | 完成 |

## 端到端证据

### 1. 本地 Super Agent 工具任务

脚本：

```text
scripts/local_sa_e2e_check.py
```

结果：

```text
ok: true
route_ok: true
async: ok=true
独立 DSH 会话: session-835fb8bf-...
status: done
final: local-sa-e2e-ok
steps:
  tool run_code
  result ok=true
```

### 2. 文件创建任务

```text
任务：创建 .sa_verify.txt，内容 hello，并读取回复
status: done
final: hello
steps: 2
文件存在且内容为 hello
```

### 3. Super Agent 调度 UI 验收

```text
plan_preview: 计划：3 子会话 · govern → dispatch_parallel → collect → unify → learn → restore_main
queue_status: done
queue_answer: Super Agent 统一输出：实机UI验收通过
（汇总来源：子1 / 子2 / 子3）
elapsed_s: 20.1
```

### 4. 全量审计

```text
audit_ok: true
fails: []
```

### 5. 并发配置

```text
GET  /api/agent/local/config → max_concurrent=2
POST /api/agent/local/config → max_concurrent=3
GET  → 3
POST → 2
```

### 6. 子会话恢复

```text
清空 children 后 _app_state_ensure()
restored: ['子1', '子2', '子3']
file_children: 3
```

## 已知限制

1. DSH 执行会话本身未做物理归档/删除；仅从界面去重并在绑定清理时解除绑定。
2. 复杂多步骤任务依赖 DSH 自身规划能力，本地 Super Agent 暂不做显式分步编排。
3. 自动失败重试尚未实现，失败任务需要手动重试或新会话重试。
4. 部分 e2e 断言存在时序抖动，重跑可通过。

## 结论

统一本地 Super Agent 已能通过对话完成：

- 闲聊/解释类本地任务
- 文件读写
- 工具/命令执行
- 多任务排队与并发控制
- 失败取消、重试和中断恢复

满足当前目标的可运行验收标准。

## 提交

```text
402cde3 feat(agent): configure local task concurrency at runtime
8498398 fix(agent): restore child session registry and show concurrency limit
22b0bad feat(agent): hide bound execution sessions from DSH history
```
