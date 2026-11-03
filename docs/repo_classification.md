# 仓库分类与自动管理

DSH 把仓库按逻辑分类管理（分类清单：`.github/repo_manifest.json`，v3 于 2026-11-03 随根目录迁移细化）：

| 分类 | 用途 |
|---|---|
| release_history | 发布/收束报告：根目录当前版本 2 份 + `docs/releases/history/` 历史 234 份（118 个版本） |
| scratch | 根目录过程脚本与临时说明（`_probe_*`/`_run_*`/`_local_run*` 等；大部分补丁/诊断脚本已于 2026-11-03 本地归档） |
| app | 本地 Web 工作台、启动器、前端 |
| engine | 元DGTF 引擎、dgtf_v2、评测、配置、门禁入口 |
| local_model | 本地模型训练/服务/调度相关（`local_model/`、`llm_sft/`、`dgtf_local_llm/`） |
| docs | 设计、发布、报告、审计 |
| ops | 启动/部署/仓库管理脚本、CI、依赖清单 |
| runtime | 运行态状态（默认不应提交） |
| archive | 临时目录/历史 scratch（`archive/` 本地保留、不入库） |
| legacy | 未匹配到以上分类、以 `_` 开头的残余文件 |
| other | 未归类 |

## 自动操作

- 每次 push / PR 运行 GitHub Actions `repo-classification`。
- 自动生成 `reports/repo_classification.md` 与 `.json`。
- CI 对 `runtime`、`archive` 被 tracked 给出警告。
- 本地 commit 后，`.git/hooks/post-commit` 自动运行 `dsh_repo_manage.ps1` 推送已提交内容。

## 本地命令

```powershell
python scripts/dsh_repo_classify.py classify
python scripts/dsh_repo_classify.py check
python scripts/dsh_repo_classify.py status
```

## 边界

分类本身**不移动物理路径**；物理迁移是单独一次、带门禁复核的整理（2026-11-03）。

2026-11-03 迁移后的根目录留存口径：

- **当前版本报告（2 份）**：`scripts/release_process_check.py` 的 P2 要求当前版本
  `V<当前版本>-发布报告.md` / `-收束报告.md` 必须位于根目录，因此 V2.2.126 两份**必须留根**。
- **历史发布/收束报告（234 份）**：已迁 `docs/releases/history/`（tracked，索引 `history/INDEX.md`）；
  迁移前已做全仓引用扫描，`docs/final_status.md`、`docs/releases/V2.2.3.md`、`.github/repo_manifest.json`
  等引用已同步更新。
- **过程补丁/诊断/提交说明/审计脚本（84 个）**：已迁 `archive/temp_scripts/v2_2026-11/`（本地归档、
  不入库，公开 Git 仅留历史提交）；`_probe_v1232_audit.py` 因 fast_gate audit70 等三处硬编码，**留根**。
- 运行态临时文件（`docs/abrun_*.log`、根 `_app_*.log`、`_audit_tmp/`、`__pycache__/`）已在
  `.gitignore` 中排除；本地证据由 `archive/logs/` 与 `_archive/` 留档，不参与公开仓库。
