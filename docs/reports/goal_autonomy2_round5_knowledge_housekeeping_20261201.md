# 新目标第5轮：知识提案超期自治关闭

## 实现

- autopilot 每轮检查 pending 知识提案。
- 超过7天仍未达到切换门 → SA 自主 supersede。
- 保留知识条目与复核记录，新证据变化再评估。
- 新增 action=knowledge_housekeeping 手动验收。
- App 2.16.243。

## 验证

- 创建合成超期知识提案 prop-kn-test-autonomy。
- action=knowledge_housekeeping：closed=1。
- 状态 superseded，resolved_by=sa_autopilot。
- 原因：超过7天未达切换门，保持现状。
- 测试文件已删除。

## 状态

- 12/12 effective；pending 常规队列保持0。