# 底层原理深读：server

- 文件：dgtf_app/server.py
- 行数：29852
- 角色：本地 App/HTTP 入口：API 路由、守卫、服务启动、面板与自治线程接线

## 关键符号

- class _QuietThreadingHTTPServer：ThreadingHTTPServer that does not log normal client disconnect errors.
  - get_request()
  - handle_error()
  - server_bind()
  - process_request()
  - server_close()
- class _TimedLock：带超时的锁上下文：锁忙时立即返回 False，调用方用缓存兜底。
  - __init__()
  - __enter__()
  - __exit__()
- class Handler：
  - log_message()
  - _download()
  - _stream_open()
  - _stream_write()
  - _json()
  - _auth_note()
  - _effective_token()
  - _loopback_client()
  - _cookies()
  - _send_cookies()
- def _file_mtime(path)
- def _note_shutdown(reason)
- def _latest_readout_payload(force)：最近一个真正执行过层的产物的 14 类统一读数；带 15s 缓存，供 API 与 dashboard 共用。
- def _latest_hierarchy_payload(force)：读数台独立分层卡：取最近一个含 answer_hierarchy 的产物（含子目录）。
- def _display_answer_state(d)：只读展示用：返回 `(has_answer, answer_text, stop_reason)`。  ★ 历史产物可能把 `__BUDGET_STOP__` 当正文写进 answer_summary；   前端/接口不允许把它当答案展示，
- def _display_safe_packed(d)：给前端返回 packed 前，把答案出口统一成「未就绪」可读字段。
- def _pack_only_payload(limit, query)：P3-A：pack-only 只读结构化浏览；不生成/不伪造 md。
- def _safe_id(value, default)：只允许本地文件/会话 ID 使用安全字符，避免路径拼接注入。
- def _safe_basename(value)：去掉目录部分，只保留文件名。
- def _capture_screenshot(save)：用 Windows PowerShell/.NET 截全屏（无需 Pillow）；返回 data URL + 本地路径。
- def _capture_region(x, y, w, h)：直接截取屏幕上的一个物理像素区域（不先截全屏），返回 PNG data URL。
- def _maybe_gzip_json(data, accept_encoding, remote)：按需 gzip：≥16KB 且客户端接受 gzip 且（远程或强制）才压缩。
- def _static_etag(path, data)
- def _header_safe(value)：响应头值去掉 CR/LF，避免 response splitting。
- def _load_csrf_token()：CSRF 令牌跨 app 重启保持稳定，避免旧标签页提交全部 403。
- def _wb_issue_token(ttl, before)
- def _wb_token_info(tok)
- def _wb_token_ok(tok)
- def _routable(ip)：这个地址能不能出网（= 有没有 IPv4 默认路由）。  做法：把 UDP 套接字 **bind 到该地址**再 `connect` 一个公网 IP —— 内核必须按 路由表选路，选不出来就抛 `WSAENETUNREACH`。**不发任何
- def lan_ips()：本机所有非回环 IPv4，按「能出网」优先排序 —— 返回 `[(ip, 能否出网), …]`。  ★ 为什么**不能**只按「默认路由出口」排：那只是「去公网走哪块网卡」，   跟「手机连在哪个网段」是两回事。实测这台机器上，默认路由出口
- def lan_ipv4()：只要地址（保持老签名 —— `_audit_tmp/_r42_lan.py` 在用）。
- def _tls_dir()
- def _harden_key_acl(path)：Windows: 私钥只给当前用户/SYSTEM/Administrators，去掉继承权限。
- def _ensure_tls_cert()：本地 HTTPS：本地 CA + 服务器叶子证书（CA:FALSE + serverAuth + SAN）。  不再把带 CA:TRUE 的自签名叶子直接当服务器证书。CA 根只用于签发本机 localhost/127.0.0.1 叶子证书
- def _tls_context(cert, key)
- def _log_redact(text)：脱敏一行日志；返回 (脱敏后文本, 替换次数)。
- def _log_candidates(name)：白名单名字 → 候选文件（按优先级）。路径由服务端算，不接收外部路径。
- def read_log_tail(name, tail)：读白名单日志的尾部（最多 512KB / tail 行），脱敏后返回契约字段。  不存在的文件 ⇒ FileNotFoundError（路由转 404）；读取失败 ⇒ OSError（500）。
- def make_server(host, port, token, verbose)：建好（**不启动**）服务。  ★ 为什么抽出来：本机 sandbox 在命令结束时会把子进程全清掉 —— 验收只能在   **同一个进程**里起服务（`_audit_tmp/_r42_lan.py` 就是这么用的）。
- def _agent_daemon_paths()
- def _pid_alive(pid)：跨平台判断 PID 是否还活着（Windows 用 GetExitCodeProcess）。
- def _mtime_age(path)
- def _read_last_log(path, limit)
- def agent_daemon_status()：返回常驻 Agent 的只读状态；不启动、不修改任何东西。
- def start_agent_daemon(interval, knowledge_every)：确保常驻 Agent 在跑；已在跑就复用，不重复拉起。
- def stop_agent_daemon(timeout)：只停本进程拉起的实例；外部/复用实例不动。
- def _autopilot_lock()
- def _autopilot_cfg_load()
- def _autopilot_cfg_save(cfg)
- def _autopilot_decision(prop)：返回 (auto: bool, reason)。只对 pending 做初判；confirmed 视为人工已确认。
- def _autopilot_knowledge(prop)：自动修复前检索相关技术知识；结果作为学习材料拼进修复提示。
- def _autopilot_spawn_proposal()：从队列挑一条尚未提案的任务，交给 DSH Agent 读项目后生成修复提案。
- def _autopilot_learn()：常驻期学习：检索当前技术知识，供修复时复用。
- def _autopilot_scan()：常驻期自主审视项目：让 DSH Agent 读项目后生成优化提案（不直接改）。
- def _autopilot_self_propose()：没有待处理提案时：读项目现状 + 知识库/检索，自学习并提出优化/修复提案。
- def _autopilot_cycle(force)：一轮常驻：安全提案自动确认并修复；不确定项留人工。  force=True 时由总守护巡检/手动触发，即使 App autopilot 线程关闭也执行本 轮安全闭环+提案修复。
- def _autopilot_loop()
- def _autopilot_status()
- def _autopilot_action(action)：手动触发常驻能力；与自动周期共用同一套节流记录。
- def _autopilot_start(interval, knowledge_every, start_daemon)
- def _autopilot_stop()
- def _git(args, timeout, stdin_text, limit)
- def _git_snapshot()：脏文件名集合。  ★ 必须用 `-z`（原样路径）：非 ASCII/含空格名在普通 porcelain 里会被转义成   `"\346..."`，与 `_git_fingerprints()` 的键对不上，指纹比对会全部落空。
- def _git_fingerprints()：当前所有脏文件的内容指纹 {path: git hash}（已删除的记空串）。  ★ `_git_snapshot()` 只有文件名：任务开始前就已改过、本轮又被 DSH 改动的   文件前后同名，集合差是空的 ⇒ 会漏提交。指纹才能看出「
- def _backup_list_payload()：备份列表（含每个文件 sha256；10s 展示缓存由调用方加）。
- def _git_status()
- def _open_github_desktop()
- def _is_placeholder_plan(plan)：方案为空或仍是批量自审占位符 ⇒ 不可确认、不可进入修复。
- def _plan_paths(plan)：从提案计划抽取显式文件路径；自动提交只放行计划点名的新文件。
- def _commit_scope(paths, allowed)：自动修复只提交源码/文档；运行记录、缓存和计划外新文件不进提交。

## 调用关系

- _file_mtime → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _note_shutdown → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _latest_readout_payload → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _latest_hierarchy_payload → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _display_answer_state → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _display_safe_packed → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _pack_only_payload → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _safe_id → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _safe_basename → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _capture_screenshot → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _capture_region → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _maybe_gzip_json → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _static_etag → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _header_safe → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _load_csrf_token → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _wb_issue_token → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _wb_token_info → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _wb_token_ok → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _routable → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- lan_ips → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- lan_ipv4 → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _tls_dir → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _harden_key_acl → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _ensure_tls_cert → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _tls_context → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _log_redact → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _log_candidates → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- read_log_tail → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- make_server → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _agent_daemon_paths → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _pid_alive → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _mtime_age → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _read_last_log → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- agent_daemon_status → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- start_agent_daemon → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- stop_agent_daemon → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _autopilot_lock → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _autopilot_cfg_load → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _autopilot_cfg_save → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER
- _autopilot_decision → ArgumentParser, BoundedSemaphore, CloseHandle, Counter, Event, FileNotFoundError, GetExitCodeProcess, Lock, OpenProcess, POINTER

## 状态与 IO

- dgtf_memory"
- dgtf_memory/")
- dgtf_memory/"):
- dgtf_memory/",
- dgtf_memory/.access_token",
- dgtf_memory/agent_console/outbox_delivery.jsonl"})
- dgtf_memory/agent_console/outbox_delivery.jsonl"}]
- dgtf_memory/agent_knowledge.jsonl"
- dgtf_memory/agent_results.jsonl")[-200:]}
- dgtf_memory/api_usage.json
- dgtf_memory/dsh_web_url.txt。
- dgtf_memory/faulthandler_on
- dgtf_memory/hot_topics.json：按9个领域补足热点问题，"
- dgtf_memory/patrol_state.json
- dgtf_memory/super_agent_workers",
- dgtf_memory/tls
- dgtf_memory/、app
- dgtf_memory/产物/日志/缓存带进
- 读写信号：Path(、Popen、json.dump、json.loads、open(、os.replace、requests.、socket.、sqlite3、subprocess、urllib.、winreg、write_text

## 安全/恢复点

- PAUSE
- STOP
- approval
- budget
- cancel
- gate
- heartbeat
- lease
- rollback
- stale
- verif

## 不变量

- 写接口过 _guard
- 静态资源/API 版本一致
- 长任务异步/超时保护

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