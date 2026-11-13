# App V2.11.62 发布说明

日期：2026-11-13
主题：恢复统一会话头部显示

## 改动

- 移除 `body.sa-agent-mode .runlog-head{display:none}` 隐藏规则；
- 统一 Super Agent 会话恢复显示 runlog 头部：
  - 状态 badge
  - 统一标题
  - 元信息
  - 右侧操作按钮
- 内容区仍只保留用户消息、四类过程分组和输出结果，不恢复 lane 内标题与“运行输出”分组。
- 版本号 2.11.61 → 2.11.62，缓存标记 `2.11.62-header-restore`。

## 验证

- `node --check app.js` PASS。
