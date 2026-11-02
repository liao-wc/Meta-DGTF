# DSH 巡检报告 · 历史领域

时间：2026-11-02T19:18:00+08:00
题目：考古工作“十五五”规划将重点推进哪些项目？
状态：真实全链路完成，answer_quality=verified，answer_ready=false

## 检查项

- App 2.1.10 / Engine 2.2.124
- App 全方位检查（含 UI 自动化）
- 全产物库审计
- 提案复评与新增
- 技术知识 triage
- 热门话题九领域更新
- 真实全链路运行

## 修复项

- 本轮无 App 代码修改
- 热点库更新至 92 条
- audit 提案复核
- 读数台保持 85% 半透明并保留顶部裁切修复

## 真跑结果

- run_id：20261102_190151_0bf8fa
- status：done，exit_code=0
- wall：974.3s
- tokens：961364
- calls：98
- start_balance：¥40.0
- end_balance：¥37.24
- 单跑成本：¥2.76
- packed：outputs/20261102_191805_考古工作“十五五”规划将重点推进哪些项目.packed.json
- quality：0.5902
- answer_quality：verified
- answer_ready：false
- process_ready：true
- flags：duty_short

## App / 产物库

- App 检查 PASS；版本一致性 PASS；UI 自动化 PASS
- 产物审计完成；系统检查完成
- 质量/配对/重复题仍需人工确认

## 技术知识

- triage：PASS
- Search/Fetch 已落地；CADF 保留人工
- 热点库 92 条

## 验证

- 真实任务 status=done，exit_code=0
- wall=974.3s，无 timeout/stalled
- 余额差=¥2.76
- quality=0.5902，answer_quality=verified，answer_ready=false
- 报告门禁 CHECK PASS

## 风险

- answer_ready=false，duty_short 仍存在；覆盖不足
- 余额剩余约 ¥37.24
- 产物质量/配对/重复题仍需人工确认
- 未执行 git push
