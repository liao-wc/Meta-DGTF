# DSH 巡检报告 · 经济领域

时间：2026-11-03T10:25:00+08:00
题目：央行开展证券、基金、保险公司互换便利操作意味着什么？
状态：真实全链路完成，answer_quality=verified

## 检查项

- App 2.1.26 / Engine 2.2.124
- agent_daemon 常驻，正在持续追踪技术知识提案
- App 全方位检查（含 UI 自动化）
- 全产物库审计
- 提案复评：43 条知识复评提案保持 pending
- 技术知识 triage
- 热门话题九领域更新
- 真实全链路运行

## 修复项

- 本轮无 App 代码修改
- 热点库更新至 97 条
- 知识提案保持可复评 pending；未强行关闭
- audit 提案复核

## 真跑结果

- run_id：20261103_100237_144d6a
- status：done，exit_code=0
- wall：1384.5s
- tokens：913605
- calls：116
- start_balance：¥8.2
- end_balance：¥4.84
- 单跑成本：¥3.36
- packed：outputs/20261103_102540_央行开展证券基金保险公司互换便利操作.packed.json
- quality：0.9622
- answer_quality：verified
- answer_ready：true
- process_ready：true
- flags：duty_short

## App / 产物库

- App 检查 PASS；版本一致性 PASS；UI 自动化 PASS
- 43 条知识复评提案为 prop-kn-*，manual 分类，不自动改源码
- 产物审计完成；系统检查完成

## 技术知识

- triage：PASS
- agent_daemon 已生成 44 条知识提案；43 pending / 1 expired
- Search/Fetch 已落地；CADF 保留人工
- 热点库 97 条

## 验证

- 真实任务 status=done，exit_code=0
- wall=1384.5s，无 timeout/stalled
- 余额差=¥3.36
- quality=0.9622，answer_ready=true
- 报告门禁 CHECK PASS

## 风险

- answer_ready=true 但 duty_short 仍存在
- 43 条知识提案待人工/DSH 复评，未自动关闭
- 余额剩余约 ¥4.84，低于 ¥5 降级阈值
- 产物质量/配对/重复题仍需人工确认
- 未执行 git push

## 提案逐条自审（本轮）

- 审查对象：43 条知识提案（pending/closed 快照）
- 自动修复候选：0；需人工确认：43
- 风险：high 1 / medium 7 / low 35
- 高风险/中风险 8 条已重开为 pending，等待人工确认
- 详细报告：docs/reports/proposals_self_review_20261103_1041.md
- 逐条结果：docs/proposals_self_review_latest.json
