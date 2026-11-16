# Meta-DGTF 生产就绪评估（2026-11-15）

## 1. 版本与运行态

- App：2.11.236
- 引擎：V2.4.1
- App /api/ping：ok
- 统一大模型 KEY：Super_Agent_API_KEY
- D 盘可用：约 30.5 GB

## 2. 门禁证据

| 门禁 | 结果 | 证据 |
|---|---|---|
| FAST GATE | 32/32 PASS | docs/fast_gate_latest.json |
| silent14 | 14/14 PASS | docs/acceptance_shards/latest.json |
| acceptance_cycle | ok=true，255.3s（<5分钟，2.11.236） | docs/acceptance_cycle_latest.json |
| full34 | 34/34 PASS（2.11.236） | docs/acceptance_full34_latest.json |
| app_full_check | rc=0 | docs/app_audit_latest.json |
| system_check | fails=[] | docs/system_audit_latest.json |
| outputs_consistency | PASS | docs/production_slo_latest.md |

关键修复：

- answer_gates 在答案注入后重算（answer_at_stop / early_solve）；
- worktree isolation prepare 15s→45s→120s，独立 local_session_id；
- 本地任务中断宽限300s→900s；orphan worker宽限300s→900s；
- App 人工确认面板与 human_confirmations API；
- secret_scan 接入 CI/系统检查/验收循环。
- CADF 盲评包与 App case_id/A-B 顺序对齐；
- acceptance_cycle 预同步数字、fresh gate 缓存、磁盘守卫；
- local_run 队列等待与分段计时。

## 3. 成本与质量口径

- DeepSeek 官方价目：USD，deepseek-chat 映射 Flash 档；
- CNY：PBOC/CFETS 2026-11-13 中间价 6.7152 快照；
- 最新环境真跑：llm_calls=20，llm_tokens=83466，
  cost_usd=0.023153，cost_cny=0.1555；
- 引擎 quality 仍为 unverified（未完成外部验证/人类签署），不冒充 verified。

## 4. 通用能力评测

MMLU dev 全集（57 学科 × 5 题 = 285）：

- direct：239/285 = 83.9%
- CoT：260/285 = 91.2%（+7.3pp）
- SC3 150 题：139/150 = 92.7%，与 CoT 相同，约 3 倍成本，决定不集成。

证据：

- docs/super_agent_mmlu_eval_500.json
- docs/super_agent_reasoning_cot_285.json
- docs/super_agent_reasoning_sc3_150.json

## 5. CADF 上下文裁剪

- 自动 A/B：baseline/pruned 30/30，tokens 31773→1847（-94.2%）；
- 独立 deepseek-reasoner 盲判：30/30 ties，5.0/5.0，not worse；
- 人工盲评：2026-11-16 用户决定取消，不再作为灰度前置；
- 自动 A/B 与独立判官证据保留，CADF 自动裁剪保持现状。

## 6. App UI 验收

- 浏览器回归：page.loaded、draft.restored、两轮消息保留、
  ext.status、screenshot.saved 均 PASS；
- 截图：docs/evidence/super_agent_ui_20261115.png。
- 人工确认为模态框：docs/evidence/human_confirm_modal_20261115.png。
- 人工确认面板：6项可在 App 勾选保存。

## 6.1 安全事件

- 35 个归档文件工作树已脱敏为 REDACTED_SECRET；
- git 历史精确范围：2 个提交 / 35 个路径；
- secret_scan 三层防护：CI、app_system_check、acceptance_cycle；
- 当前 tracked_secret_hits=0；
- 历史重写已完成并 force push（2026-11-16，fsck=0）；旧 Key 轮换仍需人工执行。

事件记录：docs/security_incident_20261115_keys.md

## 7. 待人工确认

1. CADF 人工盲评已取消，不再作为生产门禁。
2. 真实 GITHUB_TOKEN / FEISHU_WEBHOOK_URL 配置与联调。
3. _audit_tmp 归档清理保留期与授权。
4. 生产计费口径已确认：官方 USD 价目 × PBOC/CFETS 结算日中间价快照（docs/billing_fx_policy.md）。
5. 工作区并发未提交修改的范围清理授权。
6. 归档明文 Key 轮换与 git 历史清理授权（最高优先）。

## 8. 结论

自动门禁已全绿，验收循环已进入 5 分钟内，
通用能力与成本口径已有可复现实证。

但以下不能由自动侧替代：

- CADF 人工票（已取消）；
- 外部凭据真实联调；
- 归档删除授权；
- 生产计费口径（已确认）。

因此当前状态为：**自动化生产闭环就绪，人工确认项未闭环**。
