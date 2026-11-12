# Super Agent 本地自主化

## 目标

Super Agent 不依赖 DSH、不依赖远程 API，也能在 App 内完成一条真实自主闭环。

## 本地模式

    backend: dgtf_super_agent
    llm_base_url: http://127.0.0.1:8773/v1
    llm_model: local
    remote_api_enabled: false
    dsh_super_agent_takeover: false

## 接口

    GET  /api/agent/local/health
    POST /api/agent/local/selftest
    POST /api/agent/local/mission

## 门禁

    python scripts/check_local_autonomy.py
    python scripts/check_local_autonomy_mission.py
    python -m unittest dgtf_super_agent.tests.test_local_autonomy

验收判据：

- 本地链路 8772/8773 可用
- 使用 dgtf_super_agent 后端
- 使用本地 LLM 地址
- 不要求 DSH
- 不启用远程 API
- selftest 返回 ok=true，且有最终答案

## 当前实测

    task: 本地自主自检：请用一句话回答 1+1 等于几？
    wall: ~0.6s
    final: 1 + 1 = 2
    backend: dgtf_super_agent
    executed: 0 / 1 / both / all
    dsh_required: false
    remote_api_enabled: false

任务队列实测：

    POST /api/agent/local/mission -> mission-bc06342adf
    status: done
    executor: deterministic（本地）
    mission_worker 自动领取并执行，不经过 DSH
