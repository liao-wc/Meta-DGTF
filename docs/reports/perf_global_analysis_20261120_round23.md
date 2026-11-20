# 全局性能分析与优化 · Round 23（2026-11-20 下午，App 2.15.95）

> 本轮：① 全量验收第二次尝试（因 LLM 排队中止）；② 低频只读接口启动预热。

## 1. 全量验收第二次尝试（未完成）

- 16:19 启动 `final_acceptance.py`；17:04 时停在 `e2e_app_local` 实跑引擎
  （问题「成年人正常心率是多少次每分钟」），引擎进程 10min 内仅 10s CPU——基本在等 LLM。
- `e2e_app_local` 单步超时 1,800s，继续等待会让验收再拖 30min+；已中止并清理
  临时子进程（含 2 个多开的 rag_embed_service）。
- 两个历史红项已在 Round 21/22 定向验证：app_selftest **PASS 582/0**、
  sa_arch_e2e **PASS 9/9**；因此本次未完成不影响红项收敛结论。
- 结论：**本地 LLM 排队时全量验收不可用**；后续可用 `--skip-service` 做快速回归，
  或等 LLM 空闲窗口再跑完整验收。

## 2. 改动（低频只读接口启动预热）

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | 启动预热**最前面**追加 `_git_status()` / `_latest_hierarchy_payload()` / `_backup_list_payload()` | server.py | 首查 0.5-1.1s → 13-16ms |
| 2 | git status 展示缓存 3s → 15s（覆盖「预热→用户打开」窗口） | server.py | 打开面板不再每次冷跑 4 个 git 子进程 |

## 3. 优化后读数（实机 HTTP，重启后 13s）

| 接口 | 前（冷） | 后 |
|---|---|---|
| /api/git/status | 588-1,105ms | **13.6ms** |
| /api/readout/hierarchy/latest | 548ms | **15.8ms** |
| /api/backup/list | 56ms | **16.1ms** |
| /api/dashboard | 2.4-3.7s（Round 15 前） | **32.0ms** |

## 4. 验证

| 项 | 结果 |
|---|---|
| 版本 | 2.15.95，app_version_check 通过 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.95） |
| 系统检查 | ok=true，26 项，fails=[]，**warnings=[]（首次全清）** |
| fast_gate | **37/37 PASS**，文件完整性 0 bad |
| perf_sa_gate | PASS 6/6（chat p95 **48.8ms**、plan p95 0.04ms、run.json 17,533B、artifact 25,431B、cold import 135ms、app dry 32.9ms） |

## 5. 仍待优化

1. 全量验收在 LLM 排队时会卡在 e2e_app_local / fused_full_chain：可评估「服务忙→SKIP」
   或分档验收（快速档不含真实引擎长跑）。
2. 质量 KPI：verified 22.1%、answer_ready=false 82%（需人工/双盲确认口径）。
