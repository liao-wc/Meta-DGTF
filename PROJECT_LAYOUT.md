# Meta-DGTF-道生三阶模型 项目文件分类

> 本文件回答两件事：**仓库顶层怎么放**（物理结构）与**根目录文件各属于哪一类、已迁移到哪**
> （分类口径）。逻辑分类清单见 `.github/repo_manifest.json`，机器报告见 `reports/repo_classification.md`。

## 顶层结构

    dgtf_app/        本地 Web 工作台
    dgtf_super_agent/  Super Agent 测试/评测/说明（实现已迁入 dgtf_engine/sa/）
    dgtf_engine/sa/    SA 实现与内核
      arch/            11 层实现：哲学/符号/交互/编排/oracle/引擎/输出/审计/发布/验收/外部
      v2_port/         dgtf_v2 内核完整移植（133 模块 + 最新引擎快照）
    dgtf_engine/     V1/V2 引擎总目录
      dgtf_v1/       V1 引擎/报告/脚本/夹具/备份
      dgtf_v2/       V2 三平面核心
        engine/      V2 生产入口：Meta-DGTF-V2.4.41.py
    docs/            设计与发布文档（含 docs/index.html 静态门户、docs/releases/ 发布说明）
      releases/      每版公开发布说明 V<版本>.md + App 发布说明
      releases/history/  历史发布/收束报告（118 个版本 / 234 份，INDEX.md 为索引）
    artifacts/       过程产物分类
      reports/       运行/质量/分类报告
      audits/        审计证据
      bench/         评测与基准
      benchmarks/    评测数据集
      research/      研究议程
      backups/       项目备份
    configs/         配置预设
    scripts/         启动、同步、部署、安全、发布门、仓库分类
    dgtf_local_llm/  本地模型 OpenAI 兼容层（8773 适配层）
    llm_sft/         LoRA 微调
    local_model/     权重、环境、模型说明（权重/环境不入库）
    .github/         CI / Pages / Release / 安全 / 分类
    archive/         本地归档（不入库）：logs/、temp_scripts/、legacy_root/、screenshots/ 等
    _archive/        更早的 DSH 临时归档（不入库）
    requirements.txt / requirements-local-model.txt / requirements-ui.txt   运行与依赖

## 根目录分类（2026-11-03 迁移后：27 个 tracked 文件）

| 类别 | 数量 | 位置 | 说明 |
|---|---:|---|---|
| 当前版本发布/收束报告 | 2 | 根 `V2.3.1-发布报告.md` / `V2.3.1-收束报告.md` | `scripts/release_process_check.py` P2 硬性要求**必须留根**；每版发布时更新 |
| 探针脚本 | 3 | 根 `_probe_v1232_audit.py`、`_probe_answer_relevance.py`、`_probe_output_quality.py` | `_probe_v1232_audit.py` 被 `fast_gate.py` audit70 / `smoke_test.py` / `scripts/tests_acceptance_semantics.py` 三处硬编码，**必须留根**；另两个为历史探针 |
| 运行/分析脚本 | 2 | 根 `_run_v1230_w6.py`、`_w6_analyze.py` | 被 `_probe_v1232_audit.py` 的消费者清单引用 |
| 本地配置临时 | 2 | 根 `_local_run.yaml`、`_mk_local_config.py` | 被 `docs/local_model_daosheng.md` 引用 |
| 门禁/验收入口 | 2 | 根 `fast_gate.py`、`smoke_test.py` | 根目录门禁入口，不动 |
| 标准文件/配置/依赖 | 16 | README/CHANGELOG/CONTRIBUTING/SECURITY/LICENSE/NOTICE/CODE_OF_CONDUCT/THIRD_PARTY_NOTICES/PROJECT_*/dgtf_config.yaml/requirements*/./.gitattributes/.gitignore/.env（.env 本地不入库） | 根目录常驻 |

## 已迁移内容（2026-11-03）

| 内容 | 数量 | 迁移到 | 处置 |
|---|---:|---|---|
| 历史发布/收束报告（V2.0.0 – V2.2.125） | 234 | `docs/releases/history/`（tracked，索引 `history/INDEX.md`） | 保留公开可追溯；当前版本两份留根（见上） |
| 过程补丁脚本 `_patch_*.py` | 71 | `archive/temp_scripts/v2_2026-11/patches/`（本地归档、不入库） | 一次性改码过程留档，无 tracked 引用 |
| 诊断/分析脚本 `_diag_*.py` | 7 | `archive/temp_scripts/v2_2026-11/diag/` | 历史诊断，零引用 |
| 提交说明临时文件 `_commitmsg_*.txt` | 5 | `archive/temp_scripts/v2_2026-11/commitmsg/` | 历史提交说明 |
| 审计脚本 `_audit_stage_tags.py` | 1 | `archive/temp_scripts/v2_2026-11/audit/` | 零引用 |

> 迁移后根目录从 345 个 tracked 文件降到 27 个。历史报告迁移前已做全仓引用扫描：仅
> `docs/final_status.md`、`docs/releases/V2.2.3.md`、`.github/repo_manifest.json` 与同目录报告互引，
> 已同步更新为 `docs/releases/history/...`；`_patch_v22xx_engine_docs.py` 内部的历史根路径引用随脚本
> 一起归档（不再执行，仅留档）。

## 版本边界

    V2 生产：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.41.py + dgtf_engine/dgtf_v2/
    V2 测试：dgtf_engine/dgtf_v2/tests_*.py（78 个，含单引擎内联融合 / 四层目标契约）
    V1 归档：dgtf_engine/dgtf_v1/engine/元DGTF-V1.30.4.py
    V1 回滚：DGTF_APP_ENGINE=dgtf_engine/dgtf_v1/engine/元DGTF-V1.30.4.py

## 不入库

    local_model/models/
    local_model/envs/
    dgtf_memory/
    outputs/
    runs/
    cache/
    archive/            （本地归档，含 archive/logs/abrun/ 的 A/B 过程日志、archive/temp_scripts/ 的过程脚本）
    _archive/           （更早的 DSH 临时归档）
    dgtf_app/runs/
    docs/abrun_*.log    （A/B 过程日志，数值已汇总进 docs/ab_results.jsonl）
    docs/probe_*.json   （探针过程读数，tracked 的白名单除外）
    _audit_tmp/
    _app_out_*.log / _app_err_*.log

## 整理记录

### 2026-11-03（DSH 轮）
- 盘点根目录 345 个 tracked 文件并分类：236 发布史 + 96 过程脚本 + 13 标准/门禁/配置/依赖。
- 逻辑分类清单升级 `.github/repo_manifest.json` v3：新增 `release_history`、`scratch`，收紧
  `docs`/`ops`/`local_model`/`engine` 匹配；重生成 `reports/repo_classification.*`。
- **迁移**：历史发布/收束报告 234 份 → `docs/releases/history/`（含 `INDEX.md`）；过程补丁/诊断/
  提交说明/审计脚本共 84 个 → `archive/temp_scripts/v2_2026-11/`（本地归档、不入库）。
- **运行态清理**（gitignored、零 git 影响）：`docs/abrun_*.log` 168 个 → `archive/logs/abrun/`；
  `_audit_tmp/` 再建产物 → `_archive/audit_tmp_20261103/`；`_app_err_8765.log` → `archive/logs/`
  （`_app_out_8765.log` 为运行中 App 的活跃日志，保留原地）；清理 `__pycache__/`。
- **门禁**：`fast_gate` PASS 29/29；`release_process_check --pre-tag --no-scripts` PASS 29 / FAIL 0 / N/A 3；
  `audit_snapshot_numbers` 23/0；`app_version_check` ok；`dsh_repo_classify check` OK。

## 状态

- V2 生产入口：dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.41.py
- App：2.16.666（DSH 健康状态 + 熔断降级 + 自动拉起 + profile 预检 + 本地链路两段守护 + /api/health local_chain 读数 + 本地档预设 + 道生专属模式 + 三体动态计划 + 预算守卫 + DSH 实时视图 + 读数缓存 + V2 帕累托图 + BGE 缓存 + 动作执行器（六件套 + run_cmd 白名单命令））
- Engine：2.4.41（停止点答案三出口共享同一 summary 等；见 V2.4.41 发布报告）
- SA：V0.16.30（L4/L6 账本一致性 + L1 意图路由 + L2/L3 按任务类健康/超时 + L5 缓存指纹/vision/TTL 热更新/负缓存有界 + relay 记账 + App 统一入口 ctx/开关透传 + plan 探测最小化 + 小SA 状态/日志并发、审批硬门 + 自迭代门禁加固 + 熔断复位/ignore_circuit/只读健康诊断 + App 2.16.665 诊断/CSRF 接线 + Mission PAUSE/STOP 控制/超时不重跑/原子写 + 自述真实性 + 学习验证真实性 + 跨进程 state/journal/budget/approvals/Mission store 文件锁与 tick 串行 + 历史污染教训/技能对账 + App 2.16.666 SA 缓存观测/清理控制 + 自指 Why 收敛；见 dgtf_super_agent/README.md、CHANGELOG.md）
- V2 tests：118 个测试文件（tests.py + tests_*.py，逐文件独立子进程；覆盖 stage 登记 / 四层目标契约 / 题型判定 / 元层清算 / 判定审计 / 帕累托判据）
- F5：生成机制完成
- 历史融合：178 个版本 / 17 条能力轴 / readiness 1.00
- 行为融合：5 个 arm / auto 调度 / outcome UCB
- V2 命名：见 dgtf_engine/dgtf_v2/NAMING.md
- fast_gate：63 / 63 PASS（动态选最高版引擎；managed python 与系统 python 同口径；3 项预算判据独占测量）
- selftest：PASS 627 / FAIL 0（证据 docs/app_selftest_latest.json，2026-12-12）


## 2026-11-10 根目录再分类

| 类别 | 位置 |
|---|---|
| 标准文件/配置/依赖 | 根目录 |
| 门禁入口 | fast_gate.py / smoke_test.py |
| 过程产物 | artifacts/ |
| 临时根文件 | _archive/root_cleanup_20261110/ |
| 当前发布报告 | docs/releases/ |
| 运行时被占用日志 | _tsa_lan_*.log（暂留） |
