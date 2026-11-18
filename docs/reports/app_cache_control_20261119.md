# App 缓存命中率 + SA 控制 App/命令（2026-11-19）

## 1. 缓存命中率

### 问题
原 sa_core 纯回答 system prompt 顺序：

固定策略 → now_line() → 记忆块

now_line 每分钟变化，导致稳定前缀被截断，DeepSeek prefix cache 大量 miss。

### 改动
- 新增 dgtf_arch/cache_policy.py
  - observe_prefix(system, memory)：前缀哈希/复用计数
  - stable_prompt(system, memory, volatile)：稳定顺序
  - cache_report()：合并 LLM prompt cache hit/miss
- sa_core 顺序改为：固定策略 → 记忆块 → now_line
- 易变内容后置后，稳定前缀 token 可复用。
- GET /api/sa/cache 返回 hit/miss、hit_rate、prefix_seen / prefix_reused / prefix_reuse_rate、estimated_saved_tokens。

### 边界
- 命中率来自 DeepSeek 返回的 prompt_cache_hit_tokens；本地模型/CLI 没有该字段时为 0。
- 前缀复用统计是进程内；App 重启清零。

## 2. SA 控制 App / 执行命令

### 确定性导航
dgtf_arch/preflight.py 已支持打开 Super Agent 面板、刷新 App、目标暂停/恢复。

### 新入口
dgtf_arch/app_control.py + POST /api/sa/control

请求 {"task":"打开 Super Agent 面板"}
返回 {"ok":true,"kind":"app_action","action":{"name":"open_sheet","target":"view-agent"}}

请求 {"task":"执行命令: python --version","execute_command":true}
返回 {"ok":true,"kind":"command","executed":true,"detail":{"rc":0,"stdout":"Python 3.13.15"}}

约束：
- 只允许 executor_port.CMD_RULES 白名单（python 编译/版本、git 只读、node 检查）。
- 禁止 shell 元字符、路径越界、危险程序。
- 命令超时/输出截断沿用 executor_port。

## 3. App 运行效率

- SA 反馈库 list_runs 增加 run.json 缓存（TTL 15s）：首次解析全量，后续直接复用。
- 直接进程内测量：首次 list_runs(limit=300) ~422ms；缓存后 ~2ms。
- 静态资源版本化 cache tag（2.15.16）。

## 4. 验证

- SA 全量 385/385
- App 自测 506/0
- fast_gate 37/0
- final_acceptance 见 docs/acceptance_latest.json
- browser_e2e 10/10
- SA 控制探针：open panel PASS；python --version 执行 PASS

## 5. 后续边界

- prefix cache 真实命中率需要多轮真实 LLM 调用积累；当前接口已可用。
- 命令执行仍是最小只读白名单；不支持任意交互式命令。
- App 前端导航由 _saControlExecuteAction 消费；API 已可直接返回 action。
