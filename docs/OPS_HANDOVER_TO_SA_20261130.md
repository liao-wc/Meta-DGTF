# 运维交接给 SA 总守护（2026-11-30）

本文件是 2026-11-28 运维班次（`lead`）向 **SA 总守护（app_chief_guardian）** 的交接单。
总守护已接管的范围见 §1–§3，仍需人决策的两项见 §4。

## 1. 总守护已接管：维护任务新鲜度（代码级）

- 新模块：`dgtf_super_agent/src/autonomy/ops_watch.py`
  - `collect(root)` **只读**检查五个维护动作最近一次落盘的日志时间，
    不启动、不修改任何计划任务（遵守 guard 契约：只管健康与安全重启）。
- 接入点：`guard.supervise()` 每 tick 调用，结果写进 `dgtf_memory/autonomy/guard.json`
  的 `ops_watch` 字段；过期或缺日志 → `alerts.jsonl`（`kind=ops_watch`，
  severity=med，**6 小时去重**）+ `guard_events.jsonl` 的 `ops_watch_alert`。

| 监视项 | 日志 | 阈值 |
|---|---|---|
| `DGTF-BrowserE2E` 每日 09:00 | `logs/browser_e2e_scheduled.log` | 30h |
| `DGTF_CleanC_Temp` 每日 03:00 | `tmp/cleanup_c_temp.log` | 30h |
| `DGTF-CleanOrphans` 每 30 分钟 | `tmp/cleanup_orphan_browsers.log` | 90min |
| `DGTF-EmGC` 每周日 04:00 | `tmp/eml_gc.log` | 8 天 |
| `DGTF-CleanEditBaks` 每周日 04:30 | `tmp/cleanup_edit_backups.log` | 8 天 |

判定：`guard.json.ops_watch.ok == true` 即五个动作都按计划落盘；`issues` 非空时
总守护会自己告警，不需要人工值守。

## 2. 运维工具与文档（都在仓库里，随时可用）

- `scripts/ops_status.py` —— 一条命令巡检：常规 11 项；`--deep` 追加密钥扫描 /
  git 完整性 / 运行时数据完整性。
- `docs/OPERATIONS_RUNBOOK.md` —— 流程、故障处置、巡检清单、无头与电池约定。
- `outputs/_lead_audit/ops_patrol_20261128.md` —— 27 段巡检记录（含各项修复证据）。
- `scripts/install_scheduled_tasks.ps1` —— **计划任务唯一入口**（重装/改任务都改这里，
  它会生成 `scripts/hidden/run_*.vbs` 无头启动器并做电池容忍）。
- 各维护脚本：`scripts/cleanup_orphan_browsers.ps1`、`scripts/cleanup_c_temp.py`、
  `scripts/eml_gc_maintenance.py`、`scripts/cleanup_edit_backups.py`。

## 3. 边界（沿用 guard 契约）

- 总守护只管**健康与安全重启** + 本次交接的**任务新鲜度告警**；
  不做策略决策、不静默改代码、不碰审批。
- 维护动作本身仍由 **Windows 计划任务** 执行；总守护只观测，不代跑。

## 4. 待用户决策（已挂到 SA 改进动作）

1. **备份口令**：`/api/backup/create` 需要 ≥6 位口令；给了就能把「加密备份 + 校验」
   做成第 6 个维护任务（动作：`ops:backup_password`）。
2. **重启风暴收敛**（三选一）：释出流程批量重启 / `-KeepToken` 重启 /
   改 `server.py` 让无参启动复用现有 token（后者要版本 bump + 发布说明）。
   动作：`guardian:restart_rate_limit`（总守护已开）。
3. `references.jsonl` 2 条半行（0.013%）：读取端 `ReferenceMemory.load()` 已跳过，
   良性；未重写（该文件无锁追加）。

## 5. 怎么验证交接生效

```powershell
python scripts\ops_status.py                # 常规 11 项，应 0 FAIL
python -c "import json;d=json.load(open('dgtf_memory/autonomy/guard.json',encoding='utf-8'));print(d.get('ops_watch',{}).get('ok'))"
```
第二个命令输出 `True` = 总守护已在守望五个维护动作。
