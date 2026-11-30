# 测试标签页清理（2026-11-30）

## 清理前
```text
Edge 用户标签：
  tab1 Example Domain
  tab2 Example Domain
  tab3 Meta-DGTF · 个人工作台
  tab4 priority翻译 - 搜索（Bing）
  tab5 DeepSeek 开放平台
```

## 操作
```text
桌面热键 ctrl+w ×2（仅当前 Example Domain 测试页）；
未被 browser MCP 控制的两个页面用桌面热键关闭。
```

## 清理后
```text
Edge 窗口标题：
  Meta-DGTF · 个人工作台 和另外 2 个页面
保留：App / Bing / DeepSeek 用户页
两个 Example Domain 测试页已关闭
```

## 当前
```text
App：2.16.175
warnings：[]
```