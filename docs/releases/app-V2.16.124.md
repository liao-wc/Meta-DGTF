# App V2.16.124（2026-11-28）

主题：混合系统模式自愈闭环 + 四行冒烟验收 + 无头长稳观测。

## 本版改动

- **App 内建 WB watchdog 自愈**：新增 `dgtf_app/wb_chain_supervisor.py`。
  App 启动即确保 `workbuddy_chain_watchdog` 在线，每 60s 复查；watchdog 心跳
  超过 90s 才重新拉起（pythonw + DETACHED_PROCESS + CREATE_BREAKAWAY_FROM_JOB，
  无控制台）。**仅 hybrid 生效，legacy 零副作用**；只负责拉起 watchdog，不直接
  杀/拉 8080/8081/8774，职责边界不混。
- **四行冒烟验收**：新增 `scripts/hybrid_smoke_test.py`，对应分享对话的最终
  交付标准「四行全 PASS 才可声称部署完成」：
  1. 35B 主推理（llama.cpp /v1/models + chat 非空）
  2. 快通道（Forge 8081 → shim 8773 → 0.5B，choices 非空）
  3. 记忆/检索（LodeDB `effective_device=cuda` + 命中原文非空）
  4. 编排/契约（microAgents 工具 schema 非空 + SA 11 层 + DNT 三态）
  本机实跑：**RESULT PASS 4/4**（35B content='2'）。
- **长稳观测**：新增 `scripts/hybrid_stability_monitor.py`，无头采样
  8772/8773/8081/8080/8774 + App 生态兼容面 + watchdog 心跳 + GPU/内存，
  写 JSONL 与汇总；连续 ≥2 个采样点不可用才计事故，不拿单次快照冒充稳定。
- **无头约束**：watchdog、sidecar、App 重启、观测器全部 pythonw/无控制台；
  Ctrl+C 不再连带打断 8081/8774。

## 兼容性

- App 2.16.123 → 2.16.124；默认 legacy 零行为变化，32 chat golden / 11 层契约不变。
- 新增 `scripts/test_wb_chain_supervisor.py`：legacy/hybrid/拉起/失败/冷却/线程 全 PASS。
- 既有判据：本地链 43/0、SA 5/5、hybrid S1–S11、生态/部署/守护全 PASS。

## 边界

- 35B 仍是 CPU 推理（~2.8 tok/s decode）；四行冒烟是链路可用，不是吞吐指标。
- GPU 空闲仅约 200–400MiB，LodeDB 检索首查冷启动约 2.4s。
- DNT 默认关（`DNT_SA=0`）；四行冒烟只验三态纯函数与可用性，不声称线上开启。
- watchdog 由 App 内建线程 + 外部 WMI 常驻双保险；机器重启后仍以 App 自启为准。

详见 `docs/workbuddy_hybrid_deploy_20261128.md`、
`docs/reports/hybrid_smoke_latest.txt`、`docs/reports/hybrid_stability_latest.json`。
