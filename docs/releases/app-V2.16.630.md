# Meta-DGTF V2.4.6 / App V2.16.630

## 本轮三条线

### 1. SA/kernel 引擎快照改为「发版自动同步」（用户决策）

**问题**：SA kernel 硬编码跑 `v2_port/engine/Meta-DGTF-V2.4.1.py` 快照，
主引擎已到 V2.4.6——静默落后 5 个版本，SA 拿不到任何新修复。

**用户决策**：保持快照机制，但每次发版自动同步最新版，杜绝漂移。

**实现**：新增 `scripts/sync_kernel_engine_snapshot.py`：
- 从主引擎目录取版本号**最高**的 `Meta-DGTF-V*.py`（数字元组比较，不是字符串序）
- 复制成 v2_port 快照，同步更新所有锚点（port_info.ENGINE_FILE、kernel.py 两处、
  engine.py docstring、kernel_port 判据），共 7 处
- `--check` 模式只检漂移，接进 fast_gate（第 56 项 `kernel_snapshot`）
- 自检：快照可编译 + `kernel.status().engine_stale == false`

已执行同步，快照从 V2.4.1 → **V2.4.6**，`kernel.status()` 报
`engine_version=2.4.6 / production_engine_version=2.4.6 / stale=false`。

判据：`kernel_snapshot --check` PASS、`test_dgtf_kernel_port` 16/16、
`test_sa_engine_takeover` 10/10。

### 2. 主引擎 V2.4.6 parse_json 契约修复（真 bug）

同步快照后实测 kernel 跑新引擎崩了：

```
_check_input_sanity: for it in (data.get("issues") or [])[:5]
AttributeError: 'list' object has no attribute 'get'
```

**根因**：LLM 对「严格 JSON `{"issues":[...]}`」的提示偶发回顶层数组
`[...]`，`json.loads` 合法返回 **list**，而 `parse_json` 注解写
`Optional[dict]` 却真返回 list。引擎里 **39 处**调用全是
`parse_json(...) or {}` 当 dict 用 ⇒ 任何一处都可能崩。

**修法**（根因、单一）：在 `parse_json` 所有返回路径加类型归一——
list 取首个 dict 元素（LLM 常把对象包一层数组），其它非 dict 返回 None
交给调用方 `or {}` 兜底。**调用点一个不动**。

实测：原崩溃命令重跑不再抛 AttributeError（正常跑到 5 分钟被我的 timeout 杀掉，
说明已越过原来 84 秒就崩的点）。

### 3. supervisor_fresh 判据补盲区（sa_arch_e2e 断连根因）

`sa_arch_e2e` 长期报 `RemoteDisconnected`，排查绕了一大圈（误判过客户端超时、
误判过 dispatch 业务 bug），最后注入诊断 + 重启发现：**同一份判据立刻退出码 0**
——根因是 supervisor 拉起的 server 进程加载了**旧代码**，不是业务 bug。

原 `supervisor_fresh` 只比对 supervisor 脚本自身 sha，**不检查 server.py 是否
比运行中的进程新**——正是这个盲区让它长期假绿。

**修法**：`check_supervisor_fresh.py` 新增 `_app_server_fresh()`：
- 用 psutil 精确定位**真正 LISTEN 8765** 的 PID（不按 cmdline 猜，supervisor 会留多个同名中间态进程）
- 比进程 `create_time` 与 `server.py` mtime，mtime 晚 2 秒以上判红并给出重启命令

自检：注入诊断期间判据精确抓到「pid 24972 旧 525 秒」判红；重启后转绿；
移除诊断代码（字节级恢复干净）后 `sa_arch_e2e` 退出码 0。

## 判据

- `fast_gate`：**56 / 56**（新增 kernel_snapshot）
- `test_dgtf_kernel_port`：16/16
- `test_sa_engine_takeover`：10/10
- `test_sa_arch_e2e`：退出码 0
- `audit_snapshot_numbers`：23/0
- `app_selftest`：627/0；`dead_dom_refs`：82/82（无新增）
