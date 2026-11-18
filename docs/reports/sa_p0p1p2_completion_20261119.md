# SA / App P0/P1/P2 落地记录（2026-11-19）

基线：App 2.15.15，引擎 V2.4.1，SA 全量 373/373，浏览器 E2E 10/10。

## P0

### SA-REM-01 EML 归档 / GC
- 新增 `dgtf_super_agent/src/dgtf_arch/eml_maintenance.py`
- 新增 `scripts/eml_gc.py`
- MemoryLake 写入加跨进程锁 `memory_lock`
- 策略：
  - semantic 全保留
  - provenance/support/supersedes 引用保留
  - 最近 keep_last + 每 key 最新
  - 其余归档到 memory.archive.jsonl
  - 原子写 + 备份
- 实际执行：
  - before 16,877,692 B / 14,873 事件
  - after 14,530,233 B / 9,500 事件
  - archived 5,373 / archive 2,348,369 B
  - backup memory.jsonl.20261119_005707.bak
- 测试 3/3：语义/引用保留、dry-run、归档幂等。

### SA-REM-02 分类结构化
- FeedbackMemory.add_human_feedback(category=...)
- 行字段 category：quality/tool/speed/ui/bug/other
- 兼容旧 note 前缀 `【分类：...】` 并迁移
- GET /api/sa/feedback 支持 category 过滤 + stats.categories
- UI 分类按钮提交 category，不再只写前缀
- 测试 2/2。

### SA-REM-03 验收与浏览器回归
- App 自测 506/0
- 浏览器 E2E 10 步 PASS，含 SA 反馈列表/分类/选择/填写/提交
- 全量 final_acceptance 见本轮结果。

### SA-REM-04 历史 run 口径
- list_runs 合并 super_agent_runs/*/run.json
- 分类 real / synthetic（dry/性能基线）
- 默认只显示 real：21 条；含合成 183 条
- UI「含合成」开关
- 历史 run 可评价：add_human_feedback 从 run.json 补建 episode
- backfill_episodes：只回填 real，bootstrap 不更新 Q
- CLI：scripts/sa_feedback.py --backfill / --apply

## P1

### SA-REM-05 UCB 探索
- FeedbackMemory.recommend(explore=True, c=...)
- Super Agent 配置新增 feedback_rl_explore / feedback_rl_c
- 编排 reasoning/meta 记录 explore/q/ucb
- 默认关闭。

### SA-REM-06 backend Q / 成本延迟
- backend_q.json：state=task_class|cap，action=backend:<name>，GRPO 更新
- backend_scores 合并 Q
- sa_core 可选后端兜底读 prefer_backend
- reward 增加 cost 项，延迟权重调整
- stats.backend_q_states

### SA-REM-07 人类签署关联
- run.json external.human 映射 human_signed/human_label
- GET signed_only=1 过滤；counts.signed
- UI「只看已签署」开关
- 不改签署结论。

### SA-REM-08 向量召回
- 哈希稀疏向量（256 维）+ cosine
- 混合分数 0.6 词法 + 0.4 向量
- 无外部 embedding 时回退；recall 返回 sim/vec/score
- 测试。

### SA-REM-09 记忆注入清洗
- _clean 过滤 ignore previous/system:/developer:/<|...|>/reveal secrets
- memory_block 统一清洗与字符预算
- 测试注入样本。

### SA-REM-10 浏览器 UI 回归
- scripts/browser_e2e_check.py 增加 SA 反馈步骤
- docs/browser_e2e_latest.json PASS。

### SA-REM-11 工作区收敛
- 新增文件按功能分批提交；运行时证据/账本不混入功能提交。
- 详见 git log。

## P2

### SA-REM-12 外部通道
- `dgtf_super_agent/src/integrations/external_channels.py`
- email/webhook/ci 配置框架；默认 enabled=false / dry_run=true
- `scripts/external_notify.py --init-config`
- 默认不触网；测试 3/3。

### SA-REM-13 DSec 风格 reward hacking
- reward_hacking_risk：审计/发布/验收/外部证据缺失检测
- 高奖励缺证据时 cap 0.55，episode 记录 reward_hacking 原因
- 测试。

### SA-REM-14 上下文/缓存策略
- `context_policy.py`：稳定前缀、预算截断、可重复渲染
- memory_block 支持 max_chars，sa_core 读 memory_max_chars
- 测试 2/2。

### SA-REM-15 机器级无头
- `scripts/install_headless_machine.py`
- 需管理员写 Python 安装目录 site-packages
- --install/--uninstall/--status
- 仍按项目路径激活，不污染无关项目。

### SA-REM-16 复杂任务覆盖
- scripts/complex_live.py TASKS 3 → 6：
  - 文本统计、缓存 TTL、配置加载、矩阵、CLI、JSON 校验
- 原 3 条证据仍可重放。

## 边界 / 未做

- EML 热文件仍保留被 semantic 引用的事件，14.5MB；进一步压缩需要语义历史归档策略。
- 向量是哈希稀疏向量，不是模型 embedding。
- UCB 默认关闭，需要配置显式开启。
- 外部通道只做框架与 dry-run，真实凭据未配置。
- DSec 仍是检测/限权，不是完整隔离沙箱。
- 机器级无头需管理员执行。
- complex_live 新 3 条任务尚未生成真实 LLM 证据，只提供任务定义。

## 最终验证（2026-11-19）

- SA 全量单测：373/373 PASS（skipped=1）
- App 自测：506/0
- fast_gate：37/0
- final_acceptance --skip-service：PASS 40 / SKIP 9 / FAIL 0（49 steps）
- browser_e2e：10/10 PASS
- P0/P1/P2 自检：见 docs/reports/p0p1p2_verification_latest.json

## 最终边界

- EML 热文件仍含被 semantic 引用的事件，14.5MB；进一步压缩需要语义历史归档。
- 向量召回是哈希稀疏向量，不是模型 embedding。
- UCB 默认关闭。
- 外部通道仅框架 + dry-run，真实凭据未配置。
- DSec 为检测/限权，不是完整隔离沙箱。
- 机器级无头需管理员。
- complex_live 新增 3 任务尚未生成真实 LLM 证据。
