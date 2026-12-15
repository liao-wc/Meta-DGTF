# Meta-DGTF 运行维护手册（Ops Runbook）

> 最近更新：2026-11-28（运维班次 1–5）。适用本机单实例部署
> （`D:\Meta-DGTF-道生三阶模型`，Windows，用户 18432）。
> 本文只写「怎么运行、怎么查、坏了怎么办」；发布流程见 `docs/PENDING_RELEASE.md`。

## 1. 拓扑与端口

| 组件 | 端口 | 说明 |
|---|---|---|
| App 工作台（HTTPS + 口令） | 8765 | 主入口；访问口令在 `dgtf_memory/.access_token` |
| RAG embedding 服务 | 8771 | `dgtf_app/rag_embed_service.py`，父子两进程（multiprocessing spawn，正常） |
| lodedb 检索（CUDA） | 8774 | `scripts/local_model/lodedb_service.py`，父子两进程（正常） |
| TSA LAN（TLS） | 8788 | `scripts/tsa_lan_server.py` |
| llama-server | 8080 | 当前 hybrid 选中的本地模型 |
| forge.proxy | 8081 | ollama 适配层 |
| ollama | 11434 | 后端 |
| DSH GUI | 63262 | App 的 DSH 能力依赖它 |

已退役：**8772 推理服务 / 8773 OpenAI 适配层**。因此 `/api/health` 里
`local_chain.ok=false`、`local_llm_down` 等读数是**设计内**，不是故障。

## 2. 启动 / 停止 / 重启

```powershell
# 只启动/复用 App（不起浏览器；已有实例健康时幂等返回 0）
pythonw dgtf_app\launcher.py --start --no-browser

# 启动并打开浏览器（会轮换访问口令）
python  dgtf_app\launcher.py --open

# 只查健康（rc=0 表示 ok）
python  dgtf_app\launcher.py --check
python  scripts\app_health_probe.py        # 同上，任意脚本可复用

# 一键（令牌轮换/HTTPS/健康等待都封装好了；-KeepToken 不轮换口令）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start_app.ps1 -NoBrowser -KeepToken

# App 总守护（幂等；已在跑则打印 pid 退出）—— 负责 App 挂了拉起、起 chief guardian
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start_app_supervisor_detached.ps1

# 停止：优先 App 内「电源」按钮；必要时只杀 server.py 进程，守护会按策略处理
```

重启策略：**不要**在释出流程正在跑（`fast_gate` 正在执行 / git 正在提交）时手动重启，
否则会与外部重启叠加成 flap。释出列车本身会在升版后重启 App，属预期行为。

## 3. 健康检查与证据

```powershell
$t=(Get-Content dgtf_memory\.access_token -Raw).Trim()
curl.exe -sk "https://127.0.0.1:8765/api/health?t=$t"     # 聚合健康
curl.exe -sk "https://127.0.0.1:8765/api/dsh/health?t=$t" # DSH 专项
python fast_gate.py                                        # 发布门禁（42 项，有 single-flight 锁）
python scripts\app_full_check.py                           # 完整检查（62 项）
```

证据文件在 `docs/*_latest.json`（`fast_gate_latest` / `app_full_check_latest` /
`app_startup_latest` / `browser_e2e_latest` / `file_integrity_latest` …）。
运行日志在 `dgtf_memory/`（`app_supervisor.log`、`supervised_app_out.log`、
`autonomy/guard_events.jsonl`、`autonomy/alerts.jsonl`）。

## 4. 计划任务与开机自启（全部无头）

> **★ 现状（2026-12-13 核）：本节描述的登录自启项当前并未安装。**
> 启动文件夹里没有 `DGTF-后台守护.vbs` / `Meta-DGTF-后台服务.lnk`，
> 即机器重启后**不会自动起 App 与本地链路**，需手动 `scripts\start_app.ps1`。
>
> 这是用户的**有意选择——「不用的时候不该有进程在跑」**。
> 因此 `scripts/ops_status.py` 报「登录启动项 / 计划任务 FAIL」时，
> **那是事实陈述，不是待修缺陷**：它在提醒「重启后不自恢复」这一后果，
> 要不要接受由人决定。**不要把它当红项去自动补装自启**，
> 也不要为跑判据顺手拉起 8080/8081/11434/8772/8773 等常驻服务。
>
> 事实依据：`fast_gate` 在无任何服务时 **56/56 全绿**（服务型步骤正确 SKIP），
> 所以改代码/跑门禁**不需要**先起服务；只有 `--with-service` 验收或需要真跑
> 引擎/生成时才起，用完即停。

一次性安装/刷新（幂等，普通用户权限）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install_scheduled_tasks.ps1
# 加 -RunNow 会立刻各跑一次
```

| 名称 | 触发 | 作用 |
|---|---|---|
| `DGTF-BrowserE2E` | 每日 09:00 | 确保 App 在线 + 跑浏览器 E2E，日志 `logs/browser_e2e_scheduled.log` |
| `DGTF_CleanC_Temp` | 每日 03:00 | 清 C 盘 Temp 里本项目 2 天前的测试临时目录 |
| `DGTF-CleanOrphans` | 每 30 分钟 | 清「父进程已死」的 msedgedriver + headless Edge 孤儿（不碰用户 Edge） |
| `DGTF-EmGC` | 每周日 04:00 | EML 热记忆归档（只归档旧 episodic，semantic 不删）+ 备份只留 1 份 |
| `DGTF-CleanEditBaks` | 每周日 04:30 | 清理旧「发布前快照」`edit_backups`（保留最新 20 份 + 7 天） |
| 启动文件夹 `DGTF-后台守护.vbs` | 登录时 | 拉起 App 总守护（ONLOGON 计划任务需管理员，故走启动文件夹） |

**无头约定（用户要求）**：任务动作一律是
`wscript.exe scripts\hidden\run_*.vbs`，VBS 用 `WScript.Shell.Run(cmd, 0, wait)`：
`0` = 隐藏窗口，不闪控制台；需要结果的任务 `wait=True` 并把子进程退出码回传为
任务 `Last Result`。实测任务运行期间 powershell 进程 `MainWindowHandle=0`。
`scripts\hidden\` 由安装脚本按本机路径生成，已加入 `.gitignore`，缺了重跑安装即可。

**电池容忍**：任务用 XML 注册，显式 `DisallowStartIfOnBatteries=false` /
`StopIfGoingOnBatteries=false` —— 命令行 `schtasks /create` 的默认值会让笔记本
拔电源时静默跳过维护任务。`StartWhenAvailable=true` 保证错过的时间点会补跑。

另有既有启动项：`Meta-DGTF-后台服务.lnk`（launcher 起 App）、
`DGTF-SuperAgent-Autonomy.vbs`（autonomy 目标循环）。

若自己新写自动化：`.cmd`/`.ps1` 里的中文路径要 UTF-8 BOM（PS1）或 `chcp 65001`
+ UTF-8（CMD）；**更好的做法是照抄 `scripts\hidden\*.vbs` 用 wscript 隐藏窗口跑**。

## 5. 常见故障与处置

### 5.1 `profile_unsafe`（DSH profile 判据）
症状：`/api/health` 报 `dsh.state=profile_unsafe`、`/api/dsh/governed` 直接拒收。
判据（`dgtf_app/dsh_profile_doctor.py`）：`node_modules` 含 `@deepseek-ai/dsh-*`
实现包，或 `node_modules` 不是插件管理器安装的（缺 `pnpm-lock.yaml` / `.modules.yaml`）
才判红；纯工具库（cosmokit/schemastery）与合法插件安装不算。
修复：关闭 DSH 后 `POST /api/dsh/profile/repair`（只改名 + 清 dependencies，不动 bundles）。

### 5.2 冷启动门禁假红
`app_startup_budget` 预算 10s。机器被本地推理占满时会超时：检查会在测量前采样整机
CPU，忙且超预算时给 `skipped=true / verdict=skipped_busy`（放行、留证据），不误判红。
若真超预算且机器空闲 → 按性能回归处理。

### 5.3 每日 E2E 失败
先看 `logs/browser_e2e_scheduled.log`：`health=False` → App 不在线/口令失效；
`gate rc≠0` → 看同段 JSON 的失败 step（「SA 反馈列表」在负载下偶发 TimeoutException，
脚本已内置 15s 重试一次）。手工重跑：`scripts\run_scheduled_e2e.ps1`。

### 5.4 C 盘 Temp 堆积
`python scripts\cleanup_c_temp.py --days 2 [--dry-run]`。只清固定前缀、跳过 `dsh-*`
会话目录。大头上限可用它清理；`dsh-workspace-changes-*` 属 DSH 会话产物，不要手删。

### 5.5 App 频繁重启（flapping 告警）
`dgtf_memory/autonomy/alerts.jsonl` 里的 `app_flapping_sustained` 多由**释出流程的
外部重启**触发（guard 记录 `external: true`，parent 是 powershell）。发布频率高时属预期。

### 5.6 git 索引锁 / 对象缺失
- 现象：`invalid object … for 'xxx'` / `无法创建树对象`。原因为并发提交、rebase 或
  `gc` 与提交撞车。
- 处置：确认无 git 进程后删陈旧 `.git/index.lock`；`git write-tree` / `git fsck
  --connectivity-only` 自检（只剩悬空对象是正常的）。
- **本仓库补交规则**：先 `git add <精确路径>`，再 `git commit`（**不带** `-- <路径>`）。
  pathspec 式提交在该索引状态下会撞陈旧对象引用。ops 侧不 push。

### 5.7 访问口令轮换导致 401
`server.py` 不带 `--token` / `DGTF_ACCESS_TOKEN` 启动时**每次随机生成口令**并写入
`dgtf_memory/.access_token`（设计内）。外部脚本重启 App 后旧页面/旧脚本的 token 立即
失效 → 401，需重读 token 文件或重新打开带 `?t=` 的网址（本机回环刷新会自动补 cookie）。
门禁也曾踩这个坑：冷启动预算检查给临时实例随机 token，把共享口令覆盖十几秒 —— 2026-11-28
已改为**临时实例复用当前真实口令**（`c7af23c3`），门禁期间不再出现 401 窗口。
排查：`Get-Item dgtf_memory\.access_token` 看 mtime 是否与 401 时间吻合。

### 5.8 故障自愈与恢复时间（2026-11-28 实测）
杀掉 `dgtf_app/server.py` 进程（模拟崩溃）后的实际行为：
chief guardian 每 15s 巡检 → 发现 `app_down` → 自动 `restart_app` →
新实例起好 → **实测 outage ≈ 23s**（检测 ≤15s + 冷启动 ~5s）。
`app_service_supervisor` 在 chief 在线时只记 `defer restart`，不重复拉起。
兜底：若 90s 仍未恢复，手工 `python dgtf_app\launcher.py --start --no-browser`。
注意该次自动重启同样会轮换访问口令（见 5.7）。

## 6. 巡检清单（每轮/每日）

一条命令跑完下面 1/2/3/5/6/7 与 guard 异常（只读、无头，3~4s）：

```powershell
python scripts\ops_status.py          # 人读：PASS/WARN/FAIL；退出码 0=无 FAIL
python scripts\ops_status.py --json   # 机读：{ok, rows, elapsed_s}
```

以下为清单细节：

1. `/api/health`：`ok=true`、`warnings=[]`、版本与 HEAD 一致；
2. 端口 8765/8771/8774/8788/8080/8081/11434/63262 在线；
3. App 总守护、agent_daemon、autonomy(guard_only)、watchdog 在跑；
4. `fast_gate_latest` / `app_full_check_latest` 新鲜且全绿；
5. 五个计划任务 `Last Result=0`、下次触发时间正确；
6. 磁盘（C/D）、无陈旧 git 锁、无长期孤儿浏览器/驱动、配置可解析、HTTPS 证书未临期（<30 天 WARN）；
7. `guard_events.jsonl` 最近事件、`alerts.jsonl` 是否有新的 high 告警。

**深度巡检（每周 / 发布前）**：

```powershell
python scripts\ops_status.py --deep            # 一条命令：常规 11 项 + 深度 3 项（约 30s~2min）
```

等价的手工命令（需要单独看时）：

```powershell
python scripts\secret_scan.py                 # 要求 tracked_secret_hits=0（约 1 分钟）
git fsck --connectivity-only --no-progress    # 要求无 missing/broken（悬空对象正常）
python scripts\file_integrity_check.py        # 关键文件 sha256 与证据一致
python scripts\app_version_check.py           # 版本一致性
```

## 7. 变更记录（2026-11-28 运维班次）

| 提交 | 内容 |
|---|---|
| `a562f2fb` | `.gitignore`：`tools/` 整目录、个人 PDF 正文不入库，清 `$null` |
| `e7d09f88` | 冷启动门禁负载感知（忙时 `skipped_busy`，不误判红） |
| `450449bd` | DSH profile 判据收窄（插件管理器安装不再误判 `profile_unsafe`） |
| `1669a7a6` | 修复每日 09:00 E2E 计划任务（BOM/PS5.1/起始目录三处根因） |
| `08cb8db2` | 计划任务固化为 `install_scheduled_tasks.ps1`；Temp 清理改每日 03:00 |
| `996906e4` | 登录自启补上 App 总守护（启动文件夹，免管理员） |
| `c7af23c3` | 冷启动预算检查复用真实口令，消除门禁期间的 401 窗口 |
| `74c22372` | 所有自动化命令改无头（wscript 隐藏窗口）+ 浏览器孤儿清理任务 |
| `2d46e569` | agent_daemon 自登记 pid 文件（修 worker_down 误报的根） |
| `8ab21c97` | project_health 用日志新鲜度兜底 agent_daemon 存活 |
| `fbb33e9e` | 新增 `scripts/ops_status.py` 一键巡检 |
| `1439a763` | ops_status 对 FAIL 项自动重测（避开释出重启瞬时态） |
| `fb2f5656` | 「最近跑过」路由到读数台；ui_all_views 改 target 断言（16/16） |
| `9c47bc12` | ops_status 增加 HTTPS 证书到期检查 |
| `9a2afb8f` | edit_backups 保留策略（2.37GB→443MB）+ 第 5 个任务 `DGTF-CleanEditBaks` |
| `aa116f41` | ops_status 增加配置可解析检查 |
| `86db6043` | 手册补故障自愈实测（outage ≈23s） |
| `e7de9f96` | ops_status `--deep` 一键深度巡检 |

## 8. 运维交接给 SA 总守护（2026-11-30）

- 总守护已接管**维护任务新鲜度守望**：`dgtf_super_agent/src/autonomy/ops_watch.py`，
  `guard.supervise()` 每 tick 检查六个维护动作的落盘时间，结果写
  `dgtf_memory/autonomy/guard.json` 的 `ops_watch`；过期即写 `alerts.jsonl`
  （`kind=ops_watch`，severity=med，**6 小时去重**）。
- 交接单：[docs/OPS_HANDOVER_TO_SA_20261130.md](OPS_HANDOVER_TO_SA_20261130.md)
  （含监视项/阈值、工具清单、边界、待决策项）。
- 验证：`python scripts\ops_status.py` 应 0 FAIL；
  `guard.json.ops_watch.ok == true` 表示六个维护动作都按计划落盘
  （2026-12-16 新增第 6 项：`DGTF-Backup` 每日 03:30 加密备份+校验，日志
  `logs/backup_scheduled.log`，30h 阈值）。
- 第 7 个任务 `DGTF_DSH_HardRestart`（每 60 分钟）：不是常规维护动作，而是 DSH
  宿主卡死的最后兜底。`scripts/dsh_hard_restart.ps1` 先查进程 Responding、端口、
  `GET /` 三次探活（401/404 也算宿主存活）、`/api/dsh/health?deep=1` 与恢复状态；
  只有“确认卡死”（根页面三次不通或窗口连续两次无响应，且深度健康未确认 ok）
  才强杀并重启 DeepSeek Harness，带 30 分钟冷却。慢 RPC（3–10s）不触发重启。
  证据：`logs/dsh_hard_restart.log`、`docs/reports/dsh_hard_restart_latest.json`。
- 原待用户决策的**备份口令**已于 2026-12-16 落地：`.env` 提供 `backup_password`，
  `scripts/backup_scheduled.py` 执行 create/verify 并保留最新 14 份，动作
  `ops:backup_password` 已关闭。仍待用户决策：**重启风暴收敛**（动作 `guardian:restart_rate_limit`）。
