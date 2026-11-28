# App V2.16.139（2026-11-28）

## 读数台 payload 瘦身
- /api/dashboard tasks 18 条曾占 341KB，整包 568KB 超过 400KB 预算。
- dashboard 专用任务视图：只保留首屏字段，mode 只留 id/tier/engine_mode。
- 不再下发 opts/cmd/log/archive/layer_artifacts 等大字段。
- 目标：整包回落到 400KB 以内，app_perf_budget 恢复。