# DSH 巡检报告 · 心理领域

时间：2026-11-01T23:07:00+08:00
题目：全国睡眠医学领域盛会在成都举行，说明了什么？
状态：真实全链路完成，answer_quality=verified

## 检查项

- App 2.0.91 / Engine 2.2.123
- App 全方位检查（含 UI 自动化）
- 全产物库审计
- 提案复评与新增
- 技术知识 triage
- 热门话题九领域更新
- 真实全链路运行

## 修复项

- 本轮无 App 代码修改
- 热点库更新至 91 条
- audit 提案复核

## 真跑结果

- run_id：20261101_230339_6b42a1
- status：done，exit_code=0
- wall：219.8s
- tokens：614592
- calls：108
- start_balance：¥3.36
- end_balance：¥3.01
- 单跑成本：¥0.35
- packed：outputs/20261101_230718_全国睡眠医学领域盛会在成都举行说明了什.packed.json
- quality：0.5438
- answer_quality：verified
- answer_ready：true
- process_ready：true
- flags：duty_short

## App / 产物库

- App 检查 PASS；版本一致性 PASS；UI 自动化 PASS
- 产物审计完成；系统检查完成
- 质量/配对/重复题仍需人工确认

## 技术知识

- triage：PASS
- Search/Fetch 已落地；CADF 保留人工
- 热点库 91 条

## 验证

- 真实任务 status=done，exit_code=0
- wall=219.8s，无 timeout/stalled
- 余额差=¥0.35
- quality=0.5438，answer_ready=true
- 报告门禁 CHECK PASS

## 风险

- coverage 仅 0.5438，duty_short 仍存在
- 余额剩余约 ¥3.01
- 产物质量/配对/重复题仍需人工确认
- 未执行 git push
