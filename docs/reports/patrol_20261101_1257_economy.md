# DSH 巡检报告 · 经济领域（真实长跑）

时间：2026-11-01T12:57:00+08:00
题目：前三季度规上工业企业利润同比增长15.5%，意味着什么？
状态：真实长跑完成，未超时；质量 unverified

## 检查项

- App 2.0.88 / Engine 2.2.120
- 真实全链路运行
- 余额与成本窗口

## 真跑结果

- run_id：20261101_125237_77b40a
- 墙钟：262.6s
- tokens：626902
- calls：108
- start_balance：¥6.60
- end_balance：¥5.99
- 成本窗口：**¥0.61**
- 产物：20261101_125659_前三季度规上工业企业利润同比增长155.md
- packed：outputs/20261101_125659_前三季度规上工业企业利润同比增长155.packed.json
- quality：0.7839
- answer_quality：unverified
- answer_ready：false
- flags：duty_short

## 结论

- 用户判断正确：单次长跑实际成本约 ¥0.61，远低于此前按历史窗口估计的 ¥1.3–4.5。
- 本轮未触发任何硬超时，262.6s 正常完成。
- 质量仍未 verified；这是质量门问题，不是超时问题。

## 风险

- answer_ready=false / unverified，需要后续质量修复或重跑。
- 产物为真实新跑，不覆盖历史。
- 未执行 git push。

## 验证

- 真实任务 status=done，exit_code=0
- wall=262.6s，无 timeout / stalled
- start_balance=6.60，end_balance=5.99，单跑成本=¥0.61
- packed 产物存在
- 报告门禁通过
