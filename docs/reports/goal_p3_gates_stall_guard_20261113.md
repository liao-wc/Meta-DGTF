# 目标轮 3 · 生产质量门分析与卡死/陈旧锁自愈

日期：2026-11-13 14:30（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：3

## 本轮验证

1. **密钥统一（目标项 1）已闭环可证**：
   - `scripts/llm_credentials_check.py`：ok=true，policy=super_agent_key_only，
     key_source=Super_Agent_API_KEY，mismatched=[]，runtime_aliases_set=true。
   - 运行态配置 `dgtf_memory/agent_console/config.json`：`remote_key_env=Super_Agent_API_KEY`，
     代码默认值一致；旧名仅兼容镜像。
2. **两个质量子门（acceptance 剩余失败项）实测数字**：
   - replay_guard（离线事实卡重放）：`answered_now=31`（阈 80）、`gaps_cleared=0`（阈 15）、
     `official_now=32`（阈 110）——三项均不足，属真实运行数据/事实卡覆盖缺口。
   - process_gate_guard：fact packs 94（阈 80 ✓）、`standard_all_true=46/94`（0.489 < 0.75）、
     `audit_unrepaired_rows=38`（需 0）、repaired 29、waived 3。

## 本轮改动

- 新增 `scripts/acceptance_stall_guard.py`：验收/引擎跨进程锁体检 + 卡死进程检测。
  - pid:token 型陈旧锁：仅当 mtime 超阈值**且持有 pid 已死**时判定可回收（默认只报告，
    `--clean` 才删除；不触碰 OS 字节锁文件）。
  - `--stall`：采样窗口内 python 验收进程 CPU 增量为 0 即判卡死；`--kill` 才终止。
  - 实测：发现并回收 1 个真实陈旧引擎锁 `dgtf_memory/.eml.lock`（持有 pid 30164 已不存在，
    锁龄约 24h），回收后体检 ok=true；并准确识别到 1 个长跑低 CPU 的验收进程
    （pid 24852 run_super_agent_acceptance，另一并行会话所有，未终止）。

## 发布门禁现状（读数）

- release_process_check --pre-tag：PASS 26 / FAIL 6 / N/A 3。
- 剩余 FAIL：fast_gate 证据（并发跑致 31/32）、acceptance 非全绿（即上述两个质量门）、
  probe 证据早于引擎且版本 V2.3.1、fidelity 证据约 98.7h 过旧。

## 剩余（下一轮）

1. replay_guard：需要更多带官方来源的事实任务真实运行（answered 31→80、official 32→110），
   并让当前 fact_flow 能清除存量 gap（gaps_cleared 0→15）。
2. process_gate_guard：`standard_all` 46/94→≥71（层标准达标率）、`audit_unrepaired` 38→0
   （修复可判定性审计未修复行）。
3. 四层 probe 按 V2.4.1 跑 e2e 刷新（版本对齐 + 时序）。
4. fidelity_gate 重跑刷新证据。
5. 无并发窗口单独刷新 fast_gate 证据；打 app-V2.11.108 / V2.4.1 标签。
6. 把 `acceptance_stall_guard.py` 接入验收前置（stall 检测 → 先清理再跑）。
