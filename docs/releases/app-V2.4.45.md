# App 2.4.45（2026-11-10，PATCH · 低置信度提示）

## 主题

工具结果标题显示 ASR 低置信度标记。

## 改动

- tool_result 内容含 low_confidence true/True 时，摘要追加「⚠低置信度」。
- 不改动工具输出本身。
- 便于人工复核转写结果。

## 验证

- App.js 语法 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除低置信度摘要；缓存串回退 2.4.44。
