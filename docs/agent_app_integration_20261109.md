# Meta-DGTF-Agent 接入 App（2026-11-09）

## 结论

App 2.4.1 已把 DGTF-Agent 作为 App 后端服务接入：

~~~text
输入框旁按钮：DGTF-Agent
Agent 面板按钮：DGTF-Agent 配置
结果位置：App 对话展开页内
独立控制台：不再提供
~~~

后端接口：

~~~text
GET  /api/agent/team/health
GET  /api/agent/config
POST /api/agent/config
POST /api/agent/team/run
~~~

## 交互

1. 在首屏输入框输入问题。
2. 点输入框旁的 DGTF-Agent 按钮。
3. App 展开对话页，运行四子 Agent + 总 Agent。
4. 结果直接显示：
   - 状态 / 停止原因
   - 执行层 / 跳过层
   - 总 Agent 汇总答案
   - 各层摘要
   - 完整 Agent JSON（折叠）
5. Agent 面板 → DGTF-Agent 配置：
   - dry / v2 后端
   - rounds 1–6
   - token 上限
   - 墙钟上限（秒）

不打开独立页面、不另开控制台。

## 隔离边界

~~~text
App 现有 V1 任务链：不动
dgtf_engine 主 V2 调度：不动
scheduler.v2.enabled：仍为 false
execution_plane：仍为 off
~~~

Agent 代码位于根目录：

~~~text
meta_dgtf_agent/
~~~

v2 后端走独立子进程：

~~~text
App
→ dgtf_app/agent_console.py
→ meta_dgtf_agent/v2_team_runner.py
→ meta_dgtf_agent/_engine/dgtf_v2（独立 V2 运行时）
→ V2LLM
→ StatefulChainTeam
~~~

这样避免 App 进程与主 dgtf_v2 的模块缓存冲突，也不把 V2 execution plane 接管回主链。

## 成本与安全

- 默认 dry 后端；v2 需显式选择。
- App 桥接默认单次上限：
  - DGTF_AGENT_MAX_TOKENS=80000
  - DGTF_AGENT_MAX_WALL=300
- v2 子进程上限为 max_wall + 180s 外部超时。
- v2 调用串行化。
- 沿用 App 的访问口令 / Origin / CSRF 鉴权。
- 前端 API 对 /api/agent/team/run 使用 300s 超时。
- 不读取密钥值，只检查本机 .env 是否配置。

## 验证记录

### 单元

~~~text
python -m unittest dgtf_app.test_agent_console -v
3 tests OK
~~~

### App 入口

~~~text
GET /api/health             200
GET /api/agent/team/health  200 version=V0.1.22
GET /api/agent/config       200
GET /                       200 含 pill-dgtf-agent 与 dgtf-agent-config-btn
~~~

### dry

~~~text
POST /api/agent/team/run {backend: dry, rounds: 2}
→ status done
→ chain_order 0 / 1 / 0 / 1
→ steps 4
~~~

### 真实 v2

~~~text
POST /api/agent/team/run {backend: v2, question: 1+1等于几？}
→ status done
→ chain_order 0 / 1
→ calls 2 / tokens 457
→ answer 标准算术下答案为 2
~~~

## 独立验收

- 主仓集成提交 00a2796（当前已是祖先）。
- app-chain 独立验收 task-4：5/5 PASS，0 FAIL（旧独立控制台验收基线）。
- gates 独立验收 task-6：fidelity gate 395 PASS / 0 FAIL / ok=true，工作树精确还原。
- 当前主仓 HEAD：见 git log。
- 对话框内接入已完成 Edge 无头 E2E：输入框按钮 / 对话页输出 / Agent 面板配置框 / 无独立控制台入口全部 PASS。

### 对话框 UI E2E

~~~text
composer_button          PASS
panel_config_button      PASS
no_separate_console      PASS
dialog_output            PASS（runlog-body 内出现 DGTF-Agent 状态机结果/层摘要）
config_box               PASS
~~~

测试产物：docs/agent_dialog_e2e_latest.json / docs/agent_dialog_e2e_20261109.png。
可复跑脚本：python scripts/agent_dialog_e2e.py（默认写 _audit_tmp；--write-docs 才写 docs）。

## Agent 引擎快照同步

App 的 v2 后端使用隔离快照：

~~~bash
python scripts/sync_agent_engine_snapshot.py --check
python scripts/sync_agent_engine_snapshot.py
~~~

源头默认是 Agent 仓的 dgtf_engine/dgtf_v2；同步只复制非 tests_*.py 的源码，不触碰主仓 dgtf_engine。

## 已知限制

- App 控制台为同步请求；真实 v2 可能等待数十秒。
- 状态机无张力时会跳过 both/all，这是 V1 式门控行为，不是失败。
- 控制台不接管 App 原有 V1 任务链，也不改写 App 任务产物。
- 不在本接入中自动发版或 push。