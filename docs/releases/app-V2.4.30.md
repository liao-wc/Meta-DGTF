# App 2.4.30（2026-11-10，PATCH · 统计健康评分）

## 主题

统计面板增加 health_score / health_label。

## 改动

- 评分 = 70% done率 + 20% 缓存率 + 10% 阻断/错误惩罚。
- good >=80，warn >=60，risk <60。
- App 显示 健康=x/label。

## 验证

- stats health 字段 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 health 字段；缓存串回退 2.4.29。
