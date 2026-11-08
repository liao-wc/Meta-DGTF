# DSH 巡检报告 · 历史领域

时间：2026-11-08T10:48:52+08:00
题目：M39号墓葬疑现随葬铜鼎说明了什么？
状态：真实全链路完成；answer_quality=unverified；answer_ready=false

## 检查项

- App 2.4.1 / Engine 2.4.0；静态缓存 2.4.1-activity-cache
- App 全方位检查：PASS（预热活动接口后）；UI/接口/日志检查通过
- App 系统整体状态：PASS；fails=[]，warnings 仍有 _audit_tmp 体积提示
- 全产物库审计：PASS；issues=[]，packed/md 覆盖与重复题警告保留
- 提案逐条自审：pending=12（知识复评 pending），需人工 55；安全自动修复候选 0
- 技术知识 triage：PASS；actionable_without_action=0；新增 1 条 CADF 受控 A/B 提案
- 热门话题九领域：已联网核实并追加 9 条，fetched=True，source/url/confidence 完整
- 工作区：巡检前 clean；本轮有 App 缓存修复、CHANGELOG、巡检数据变更
- App 版本一致性：PASS；门禁 370/370；文件完整性 bad=0

## 修复项

- App 全方位检查首次失败：_app_err_8765.log 残留 2026-11-07 子进程 UnicodeDecodeError Traceback。
- 已将旧错误日志归档到 archive/logs/_app_err_8765_20261107_traceback.log，并清空当前运行日志，保留原始证据。
- GET /api/status/activity 冷读偶发 20s 超时；将活动缓存 TTL 2s→30s，并重启现有 8765 App。
- 已运行 scripts/app_release.py，缓存串更新为 2.4.1-activity-cache；app_version_check PASS。
- 热门话题更新 9 个领域；技术知识新增 CADF 提案（低风险，待受控 A/B）。
- 未修改引擎核心逻辑；未执行 git push。

## 本轮真跑

- run id：20261108_104336
- file：outputs/_e2e_local\20261108_104408_M39号墓葬疑现随葬铜鼎说明了什么.packed.json
- question：M39号墓葬疑现随葬铜鼎说明了什么？
- wall：76s；tokens：8025；calls：7
- quality：coverage=0.0；answer_quality=unverified；answer_ready=false
- flags：duty_short、expand_imbalanced、no_amp_candidates、position_all_same_structural、all_closure_gaps、core_audit_gaps
- 外部验证：completed=true；rules=pass；AI=DSH solved / Qwen fallback solved；benchmark=not_matched
- DSH 总验证：partial；runner=app-dsh-headless；self_eval=solved；Agent session 已记录
- 成本窗口：余额 8.46→8.41 CNY，窗口差约 0.05 CNY（不可归因单跑）

## 提案逐条自审

- pending：12；need_human：55；auto_fix_candidates：0
- keep_observe：46；needs_controlled_eval：7；needs_design_review：1；human_review：1
- 风险：low 46 / medium 8 / high 1

## 验证结果

- App 全方位检查：PASS
- App 系统整体状态：PASS（fails=[]，repairs=[]）
- 全产物库审计：PASS（issues=[]；警告已列风险）
- 提案自审：PASS；技术知识 triage：PASS
- 热门话题九领域：PASS
- App 版本一致性：PASS
- 门禁：370/370
- 文件完整性：PASS，bad=0
- 巡检报告门禁：PASS
- 完成回执：guard-20261108_103229（completed）

## 待人工确认风险

1. 12 条知识复评提案仍 pending；其中 1 条 high 风险，7 条需受控评测，未自动应用。
2. 真跑答案为空、answer_quality=unverified，不能当作已核实事实；需人工判断是否重跑或标注。
3. DSH 总验证为 partial：Qwen 欠费回退 DSH，且外部基准 not_matched，AI 双评不是独立双 provider。
4. 全产物库仍有 packed 无 md 204 条、md 无 packed 1240 条、重复题 86 组、answer_ready=false 353 条；需人工确认清理/补跑策略。
5. App 活动接口缓存修复改变运行时行为，已通过 App 全检查与门禁；发布前仍需人工确认。
6. _audit_tmp 体积约 850MB，系统检查提示但未删除；需人工决定清理。
7. 本轮未 push；所有变更留在本地工作区。
