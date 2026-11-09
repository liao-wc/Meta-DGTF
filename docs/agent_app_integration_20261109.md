# Meta-DGTF-Agent 接入 App（2026-11-09）

## 结论

App 2.4.1 已增加独立 Agent 控制台入口：

~~~text
GET  /agent
GET  /api/agent/team/health
POST /api/agent/team/run
~~~

控制台使用四子 Agent + 总 Agent 的 V1 式状态机，支持：

~~~text
0 / 1 / both / all
目标路线 / 子路线
父帧 / 子帧
skip / jump / reentry
checkpoint / resume
synthesis
dry / v2 两个后端
~~~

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

## 页面与入口

- App Agent 面板工具栏：Agent Team 控制台 ↗
- 直接地址：/agent
- 控制台页面：dgtf_app/static/agent.html
- 桥接层：dgtf_app/agent_console.py
- 路由：dgtf_app/server.py

## 成本与安全

- 默认 dry 后端；v2 需显式选择。
- App 桥接默认单次上限：
  - DGTF_AGENT_MAX_TOKENS=80000
  - DGTF_AGENT_MAX_WALL=300
- v2 子进程上限为 max_wall + 180s 外部超时。
- v2 调用串行化。
- 沿用 App 的访问口令 / Origin / CSRF 鉴权。
- 不读取密钥值，只检查本机 .env 是否配置。

## 验证记录

### 单元

~~~text
python -m unittest dgtf_app.test_agent_console -v
3 tests OK
~~~

### App 路由

~~~text
GET /api/health             200
GET /api/agent/team/health  200 version=V0.1.22
GET /agent                  200 9824 bytes
GET /                       200 含 agent-team-open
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
→ calls 2 / tokens 505
→ answer 标准算术下答案为 2
~~~

## 一键自检

~~~bash
python scripts/agent_app_live_check.py --base https://127.0.0.1:8765
python scripts/agent_app_live_check.py --base http://127.0.0.1:8799 --token testtoken
python scripts/agent_app_live_check.py --base https://127.0.0.1:8765 --v2
~~~

自检只读检查 health / /agent / 入口 / CSRF / dry 团队；加 --v2 才产生真实 LLM 调用。

## 独立验收

- 主仓集成提交 00a2796（当前已是祖先）；运行时主仓 HEAD 为 260dd95。
- app-chain 独立验收 task-4：5/5 PASS，0 FAIL。
  - 页面 / API / 单元测试 / V1 隔离 / Agent V0.1.22 全部 PASS。
  - /agent 页面 9824 bytes；dry rounds=2 得到 0/1/0/1，steps=4，done。
  - 无口令访问 401；空题 400。
- 真实 v2 验收：正式 App https://127.0.0.1:8765 返回 status=done、chain 0/1、calls 2、tokens 457。
- gates 独立验收 task-5 首轮因 8799 端口占用为 394/1；task-6 释放 8799 并带正确 PYTHONPATH 复跑：**395 PASS / 0 FAIL / ok=true**，工作树快照精确还原。
- App 健康：app.version=2.4.1、engine=Meta-DGTF-V2.4.1.py、app_version_check 9/9 PASS。
- 发布包构建验证：dgtf_update_2.4.1.zip 包含 meta_dgtf_agent、dgtf_app/static/agent.html、dgtf_app/agent_console.py、vendored V2 运行时。
- 当前主仓 HEAD：98044ec（Agent 接入提交 00a2796 为祖先）。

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