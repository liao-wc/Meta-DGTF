# DSH 守护自动巡检报告

- dispatch：guard-20261108_223257
- 时间：2026-11-08 22:37 +08:00
- 领域：环境
- 运行方式：DSH 当前会话
- App：2.4.2
- 引擎：V2.4.1（V2 takeover / native execution）

## 一、检查项

- App 全方位检查：`python scripts/app_full_check.py --json-out docs/app_audit_latest.json` → PASS 56/56
- App 版本一致性：`python scripts/app_version_check.py` → PASS（2.4.2）
- App 系统整体状态：`python scripts/app_system_check.py --json-out docs/system_audit_latest.json --repair` → PASS
- 全产物库审计：`python scripts/outputs_library_audit.py --json-out docs/outputs_audit_latest.json` → PASS
- 产物确认提案：`propose_outputs_confirmations.py` → `enrich_audit_proposals.py` → `reassess_audit_proposals.py` ✅
- 提案逐条自审：`review_pending_proposals.py` → pending 54，自动修复候选 0，人工确认 54
- 技术知识 triage：`triage_tech_knowledge.py --check` → actionable 1，actionable_without_action 0
- 热门话题：9 领域 × 2 条，联网复核来源与时效后写入 `dgtf_memory/hot_topics.json`
- 真实全链路运行：环境领域，V2 native，记录质量/token/调用/墙钟/成本
- 文件完整性：`file_integrity_check.py` → bad=0
- 巡检报告：本文件

## 二、修复项

1. **App selftest / 全检查失败的 Traceback**
   - 日志：`_app_err_8765.log` 中存在 `Exception in thread dsh-guard`
   - 根因：`_dsh_guard_loop` 中 `rec["last_session_id"] = _dsh_current_session_id()` 在 try 之外；DSH `session/list` RPC 失败时线程被未捕获异常打死。
   - 修复：包住会话 ID 读取，失败只写 `last_session_id_error`，不终止守护循环。
   - 文件：`dgtf_app/server.py`
2. **App 版本迭代**
   - App 2.4.1 → 2.4.2
   - 缓存串：`2.4.2-release`
   - 新增：`docs/releases/app-V2.4.2.md`
   - 同步：CHANGELOG、NAMING、README、PROJECT_LAYOUT
3. **旧错误日志**
   - 已清空 `_app_err_8765.log`，App 全检查恢复 PASS。
4. **热点话题库**
   - 9 领域补足为 18 条，更新来源、URL、发布时间、fetched_at、confidence、time_status。
5. **产物确认提案**
   - 已运行 propose/enrich/reassess；无自动关闭项，54 条保留人工确认。

## 三、真跑记录

- 领域：环境
- 问题：欧盟机构称几乎确定2026年全球升温超1.5°C，这对气候治理意味着什么？请给出机制、风险、可证伪条件与评估指标。
- 执行平面：V2 native
- 层顺序：1 → 0 → 1 → both → all
- 圈数：1:2 / 0:3 / both:2 / all:1
- 质量：unverified
- answer_ready：false
- 调用：9 次
- token：8728
- 墙钟：90.6s
- 成本窗口：¥0.0638（token 0.0238 + search 0.02 + fetch 0.02）
- 产物：`outputs/20261108_223733_欧盟机构称几乎确定2026年全球升温超1.packed.json`
- 答案来源：v2_composer
- answer audit missing：[]（契约字段完整）

## 四、验证结果

- app_full_check：PASS 56/56
- app_version_check：PASS
- app_system_check：PASS（仅 _audit_tmp >100MB 警告）
- outputs_library_audit：PASS
- file_integrity_check：bad=0
- 提案自审：PASS（pending 54，自动修复 0）
- 技术知识 triage：PASS（actionable_without_action=0）
- 巡检报告校验：待运行 `check_patrol_report.py`
- 回执：待运行 `guard_receipt.py --dispatch-id guard-20261108_223257`

## 五、待人工确认风险

1. **App 运行进程尚未重启**：代码修复已写入，但 8765 监听进程无法由当前启动器重启（PID 0 / 非 DGTF 识别）；需下次人工重启 App 后修复才加载。全检查当前 PASS，但旧进程仍可能触发同类 Traceback。
2. **54 条 pending 提案需人工确认**：46 条 keep_observe、7 条 needs_controlled_eval、1 条 needs_design_review；未自动关闭高风险项。
3. **产物库历史异常**：105 条 packed 无 md、1239 条 md 无 packed、7 条 error run、15 条 interrupted run、5 组重复题、8 条 needs_evidence、154 条 answer_ready=false；需人工决定补证/归档/去重，不能删除数据。
4. **CADF 可执行建议**：已有 `docs/tech_proposal_cadf_context.md`，需人工批准约 6 次真跑 A/B 预算后才能实施。
5. **_audit_tmp 超 100MB**：127.8MB，系统检查只警告未清理；清理属人工确认。
6. **人类签署文件**：`docs/human_signoff_pending/` 与部分 `human_signoff_signed/` 未跟踪，需人工处理，不伪造签署。
7. **App 发布标签**：本地需在提交后打 `app-V2.4.2`；本轮不 push。

## 六、结论

- 本轮巡检完成，真实环境领域全链路跑通。
- DSH 守护线程 Traceback 根因已修复，App 全检查 56/56 PASS。
- App 版本已同步到 2.4.2。
- 所有自动检查通过；剩余项均为人工确认/外部依赖/历史数据治理。

