# 前沿路线 · 第 16 轮：目标重试/阻塞/恢复

## 前沿检索

- llmswitch：reflection retry 默认 2 次；
- durable workflow：人工 approval 后 resume；
- 结论：失败要重试，最终阻塞并需人工恢复。

## 新能力

- run_goal_loop(retry=1)：失败后带错误反思重试
- blocked 状态 + resume_goal 人工恢复
- App API：action=tick / action=resume

## 验证

单测：agent 强制失败
- attempts: 2
- status: blocked
- resume: active

## 发现的缺陷

- “读取 /nonexistent 并报告” 被 agent 视为 ok=true
- 目标完成判定信任 run.ok，过松
- 下一步：每个 step 需要显式成功标准/验证器

## 环境

APP 2.16.460
warnings=[]
pending=0
余额 ¥6.57