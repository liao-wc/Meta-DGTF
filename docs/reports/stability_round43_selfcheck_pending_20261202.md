# 第43轮：长回答自检与一次重试（代码/单测，暂缓部署）

## 新能力（已实现，未上线）

- 长/复杂问题（问题≥50字或回答≥140字）：
  - remote 自检分类 OK/BAD（约0.5s）；
  - BAD → 自动重试一次 remote；
  - 重试结果通过质量门才采用；
  - workers 记录 self_check / self_check_retry。
- 语义门：answer_quality + self_check 双层。

## 测试

- chat_orchestrator：48 passed。
- 覆盖：BAD→重试→采用新答案；workers/calls 计数。

## 为什么暂缓部署

- guard 仅剩 app_restart_hot，02:26 最后一次重启；
- 本轮不重启，让其 1h 窗口自然冷却；
- 自检能力代码已提交，冷却窗口后批量部署。

## 当前状态

- App 2.16.355（运行上一版对话能力）。
- health warnings=[]，余额 ¥14.92。
- 最近全套：947 passed / 1 skipped / 0 failed。