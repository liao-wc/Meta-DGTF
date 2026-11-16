# Super Agent 生产发布剩余阻塞（2026-11-13）

## 结论

功能侧已基本闭环，发布门禁剩余 4 项，全部依赖真实运行数据质量与 probe 性能。

## 当前证据

App：2.11.126
Engine：2.4.1
App full check：57 / 57 PASS
V2 tests：79 / 79 PASS
fast_gate：32 / 32 PASS
fidelity gate：395 / 0 PASS
发布门禁：31 PASS / 4 FAIL / 1 N/A
通用能力评测：9 / 9 PASS（accuracy=1.0，math/code/file_tool/planning/writing/reasoning/logic/safety/translation）

## 剩余 4 项

1. acceptance 数据质量：
   - replay_guard：answered_now=31（阈80）、gaps_cleared=0（阈15）、official_now=32（阈110）。
   - process_gate_guard：fact=94、standard_all_true=46（需≥71）、audit_unrepaired=38（需0）。
2. 证据时序：
   - acceptance 旧约 22 分钟；
   - probe 旧约 9 天。
3. 四层 probe：主证据仍为 V2.3.1；正在运行的 V2.4.1 probe 已有 case0+1 部分证据 47 PASS / 0 FAIL。both case 引擎长时间无 checkpoint 更新，人工终止后 probe 标记 case both NOT_RUN；all case 自 22:25 起运行。
4. 最新真跑质量：answer_quality=unverified。

## 真实运行限制

- 事实题单次运行约 640–900s。
- 首个成功跑次为 early_solved_unverified，无法计入 verified 跑次。
- process_gate 达标预计还需约 98 条合格事实跑次，属于多小时级战役。
- probe case0 单跑超过 300s，完整 probe 预计超过 1h。
- 当前环境有并发验收/并行任务，批量运行稳定性不足。

## 已完成的闭环

- 大模型 API 密钥统一收口：Super_Agent_API_KEY。
- App 单实例锁。
- App full check 57/57。
- V2 tests 79/79。
- fast_gate 32/32。
- fidelity gate 395/0。
- 团队并行、恢复、自愈验收均通过。

## 建议

1. 在低负载专用窗口跑事实语料战役，优先产出 verified 跑次。
2. probe 使用更长超时和独占 GPU 窗口重跑。
3. acceptance 刷新放到无并发验收时执行。
4. 通用 AGI 定位需另立评测计划，不能由本次工程门禁代替。
