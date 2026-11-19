# 深度继续：1/2/4/5/6/7/8 完成记录（2026-11-19）

## 1. EML 语义历史压缩
- eml_maintenance 新增 compact_semantic：
  - 每个 key 只保留最新 semantic
  - 旧 semantic 归档，不删除
  - 热文件保留 latest + 被引用 episodic
- 实际执行：
  - hot 14,530,233 B → 3,230,867 B
  - semantic 3,695 条归档，保留 251
  - archive 15,079,250 B
- tests: test_eml_gc 4/4（含语义压缩）。

## 2. 向量召回升级
- 新增 embedding.py：本地 BGE（127.0.0.1:8771，512 维，LRU 512）
- FeedbackMemory.recall：
  - 有 embedding：0.45 词法 + 0.55 BGE cosine
  - 无服务/超时：回退哈希向量
  - 返回 vec_kind=bge/hash
- 实测 recall vec_kind=bge，相似度 0.805。
- tests: test_embedding 3/3 + 反馈单测。

## 4 + 8. DSec-lite 沙箱 + 任意命令执行
- 新增 dsec_sandbox.py：
  - 临时 cwd
  - 最小环境
  - Windows Job KILL_ON_JOB_CLOSE
  - 超时、stdin、输出截断
  - 风险模式拦截
  - audit.jsonl
- POST /api/sa/exec：
  - command / stdin / timeout_s / allow_risk
- 实测：
  - stdin dsec-hello → stdout dsec-hello，rc=0
  - rm -rf / → blocked
- tests: test_dsec_sandbox 4/4。

## 5. complex_live 任务 4-6 真实证据
- WorkBuddy 额度用尽 → 改用 DeepSeek API（Super_Agent_API_KEY）。
- complex_live 支持 --provider deepseek / --indices / --out。
- 4-6 真实生成：
  - 矩阵模块
  - CLI 拆分
  - JSON 校验
  - 3/3 PASS
- 证据：docs/reports/complex_live_evidence_4_6.json
- 重放判据：test_complex_live_evidence_4_6.py PASS。

## 6. 机器级无头实际安装
- python scripts/install_headless_machine.py --install
- 写入：
  - Python313/sitecustomize.py
  - Python313/Lib/site-packages/sitecustomize.py
- 验证：
  - 项目路径 True HeadlessPopen
  - %TEMP% False（不污染无关项目）

## 7. 工作区收敛
- 删除根级 331 个 scratch 文件（含历史 _patrol/_probe/_verify/_tmp）。
- 恢复验收必需的 _mk_fresh_selftest.py / _mk_guard_fix_selftest.py。
- 剩余 dirty 为运行时证据/账本与历史功能修改，按批次提交。

## 最终门禁
- SA 全量 393/393
- App 自测 506/0
- final acceptance 见 docs/acceptance_latest.json
- P0/P1/P2 自检 17/0
- complex 4-6 replay PASS
