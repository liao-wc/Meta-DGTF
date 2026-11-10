# 归档区

这里存放从根目录迁出的历史 scratch / 实验产物：

- `.dsh_tmp/`
- `.gate_*`
- `_ab_v1255*`
- `_salvage_from_dc9720b9/`
- `smoke55_outputs/`
- `archive/legacy_root/`：根目录历史脚本、截图、输出归档。
- `archive/logs/`、`archive/screenshots/`、`archive/temp_scripts/`：运行日志、截图、临时脚本。

这些内容不参与源码 import；本地保留可追溯。

## 2026-11-03 整理

- `archive/logs/`：顶层 23 个未追踪运行日志（`_acceptance_v22*` / `_app_{out,err}_87*` / `_audit_tmpshim.*` / `_diag_app_*` / `_e2e_rerun` / `_fg_barepy` / `_launcher.err` / `_realrun_v220*` / `_repo_manager` / `_service_8772` / `_shim_8773`）。均为 gitignore、无门禁引用。
- `archive/legacy_root/_commitmsg.txt`：顶层提交说明临时文件（gitignore R44）。注意：覆盖了 legacy_root 原有同名 2026-10-25 版本。
- `_archive/audit_tmp_20261103/`：原顶层 `_audit_tmp/`（3440 个审计变异体文件）整体迁入。探针 `_probe_v1232_audit.py` 与 smoke_test 对该路径是 `mkdir(exist_ok=True)` 写用途，会自动重建，无判据影响。

## 2026-11-03 DSH 整理轮（运行态清理，零 git 影响）

- `archive/logs/abrun/`：`docs/abrun_*.log` 168 个 A/B 真跑过程日志（gitignore「数值已落 docs/ab_results.jsonl」）。均为未追踪文件，门禁不读，迁入后 `docs/` 顶层文件 622 → 454。
- `archive/logs/_app_err_8765.log`：根目录启动器错误日志（active 的 `_app_out_8765.log` 仍在运行中，保留原地）。
- `_archive/audit_tmp_20261103/`：门禁复跑重建的 4 个 `_audit_tmp/` 文件合并回同日归档。
- 清理仓库内 `__pycache__/`（11 个目录）；`.github/repo_manifest.json` v2 与 `reports/repo_classification.*`、`PROJECT_LAYOUT.md`/`PROJECT_MAP.md` 的根目录分类口径同步更新。

## 2026-11-03 DSH 迁移轮（根目录 345 → 27 个 tracked 文件）

- `archive/temp_scripts/v2_2026-11/patches/`：根目录 71 个 `_patch_*.py`（V2.2.5 – V2.2.29 期间一次性改码脚本），无任何 tracked 文件引用。
- `archive/temp_scripts/v2_2026-11/diag/`：7 个 `_diag_*.py` 诊断脚本（零引用）。
- `archive/temp_scripts/v2_2026-11/commitmsg/`：5 个 `_commitmsg_*.txt` 历史提交说明。
- `archive/temp_scripts/v2_2026-11/audit/`：`_audit_stage_tags.py`（零引用）。
- 历史发布/收束报告 234 份（118 个版本）**不在此归档**：已迁入 tracked 的 `docs/releases/history/`，索引见其 `INDEX.md`；当前版本 V2.2.126 两份报告按发布门 P2 要求留在根目录。
- 这些脚本内部的根目录历史路径（如 `ROOT/"V2.2.24-发布报告.md"`）为当时快照，不再执行，仅作过程留档。


