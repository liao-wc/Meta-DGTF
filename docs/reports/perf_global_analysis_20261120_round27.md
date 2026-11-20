# 验收资源争用防护 · Round 27（2026-11-20 晚间，App 2.15.97）

> 全量验收再次因本地 LLM 争用导致 e2e_app_local 子进程超时（900s）；
> 本轮为两个真实引擎长跑判据加「资源独占前置」，把资源争用按三态语义记 SKIP，
> 避免误判为功能红。E10c 修复本身已在定向真跑中 18/18 通过。

## 1. 本轮全量验收结果（LLM 争用窗口）

**PASS 47 / SKIP 1 / FAIL 1**（约 44min）

| 步骤 | 耗时 | 状态 |
|---|---|---|
| fused_full_chain | 443.4s | PASS |
| v2_tests | 255.0s | PASS |
| auto_mode_local | 109.9s | PASS |
| e2e_app_local | 900.7s | **FAIL：subprocess.TimeoutExpired（LLM 争用，非判定逻辑）** |
| app_selftest / sa_arch_e2e | 83.9s / 0.7s | PASS（Round 21/22 红项保持绿） |

对比：同一 e2e 判据在 LLM 空闲窗口真跑 **18/18 通过**（墙钟 120.3s，E10c ✓）。

## 2. 改动（验收资源争用防护）

| # | 文件 | 改动 |
|---|---|---|
| 1 | scripts/local_model/e2e_app_local.py | 跑引擎前检查：本地 LLM `queue_depth>0` 或已有其它 `Meta-DGTF-V*.py` 引擎进程 ⇒ 打印 SKIP、exit 2（没跑，不判红） |
| 2 | scripts/local_model/test_auto_mode_local.py | 同上 |

验证：临时启动一个命令行含 `Meta-DGTF-V-fake.py` 的进程后执行 e2e 判据 →
输出 `SKIP: 已有其它真实引擎在运行（1 个）…`、`EXIT=2`；无争用时正常执行。

## 3. 语义说明

- 三态语义：PASS=跑了且通过；SKIP=没跑（前置不满足，含资源被占用）；FAIL=跑了且判红。
- 资源争用不属于「功能坏了」，故按 SKIP 记，并打印明确原因；
  真正的功能/性能回归仍会 FAIL（例如 LLM 空闲时墙钟超预算、E10c 不同源）。

## 4. 验证

| 项 | 结果 |
|---|---|
| e2e_app_local（空闲窗口，Round 26） | **18/18 PASS**，E10c ✓，墙钟 120.3s |
| 争用预检（伪造引擎进程） | **SKIP + EXIT=2** ✓ |
| 版本 | App 2.15.97（本轮只改验收脚本，未动 App 运行时） |

## 5. 后续

1. 在 LLM 空闲、无其它自动化抢资源时复跑完整验收，预期 PASS 48 / SKIP 1 / FAIL 0
   （或 47/3/0，取决于两项长跑是否遇到争用），并更新 `docs/acceptance_latest.json`。
2. 若希望长跑判据永远可跑，可为真实引擎判据引入独占资源队列（跨自动化统一租约）。
