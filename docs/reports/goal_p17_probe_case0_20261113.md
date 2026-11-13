# 目标轮 17 · 四层探针 case0 完成（V2.4.1）、case2 进行中

日期：2026-11-13 16:45（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：17

## 探针实跑进展（PID 22208）

- **CASE route=0 已完成**：耗时 **651.5s**，产物落盘；provenance.engine_version=**V2.4.1**
  （P6 通过）；P1/P2/P3/P4/P5/P7 等层读数与独立复算逐项 PASS（excavate=0.0、rounds_run=2、
  goal_trace 两圈、verdict 与 goal_now 同源）。
- **CASE route=0,1（both 上游）** 进行中（引擎子进程 16:26:43 起）。
- 其余两 case（0,1,both / 0,1,all）待跑；证据文件在 4 个 case 全部结束后一次性写出
  `outputs/_e2e_local/_layer_goals_probe_latest.json`。

## 判断

- 单 case 耗时约 10-30 分钟（本机 + 引擎 web/多圈负载），全量 4 case 预计还需 30-60 分钟；
  case 0 的检查项与 provenance 已证明探针链路正确，等全部 case 完成即可产出 V2.4.1 证据。

## 剩余（下一轮）

1. 探针结束后核验证据（fail=0、engine_version=V2.4.1）→ 发布门禁预期 PASS 30 / FAIL 1-2。
2. 复跑 `final_acceptance --skip-service`（进程树安全终止修好后的首次完整验证）。
3. 事实语料战役 + acceptance 质量子门。
4. 打标签 app-V2.11.x / V2.4.1。
