# 目标轮 12 · 批跑器超时杀进程树修复 + 四层探针全量真跑启动

日期：2026-11-13 16:30（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：12

## 本轮修复：批跑器超时不能真正终止引擎进程树

- 现象：并行会话用 `fact_corpus_batch.py --limit 10 --timeout 900` 跑语料时，
  第 2 题引擎进程（pid 25676，16:02:53 启动）在 900s 超时后仍持续运行到 23 分钟+
  （父进程 24220 仍阻塞），批跑整体卡死。
- 根因：`subprocess.run(timeout=...)` 超时只终止直接子进程；若孙进程持有管道，
  `communicate()` 的收尾等待会无限阻塞。
- 修复：改为 `Popen + communicate(timeout)`；超时后用 `taskkill /F /T /PID` 杀**整个进程树**，
  再以短超时回收管道。
- 验证：`--timeout 20` 实测 **20.3s 返回 timeout、无残留引擎进程**；随后清理了卡死的旧批跑树。

## 四层探针全量真跑（进行中）

- dry-run 23/23 已通过（轮 10 验证）。
- 本轮清理机器后启动全量 4-case 真跑：
  `python scripts/local_model/probe_layer_goals.py --rounds 2 --timeout 1800`
  （PID 22208，日志 runs/_probe_full2.log，产出 outputs/_e2e_local/_layer_goals_probe_latest.json）。
- 预计 40-80 分钟（单 case 约 10-20 分钟，4 case 串行）；下一轮核验 meta.engine_version=V2.4.1
  与 pass/fail 后复跑发布门禁。

## 剩余（下一轮）

1. 核验四层 probe 证据（版本 V2.4.1、fail=0、时序）→ 发行门禁应再消 2 项 FAIL。
2. 继续事实语料战役（批跑器超时修复后可安全长跑；每批用 fact_corpus_report.py 记录）。
3. acceptance 证据刷新。
4. 打标签 app-V2.11.x / V2.4.1。
