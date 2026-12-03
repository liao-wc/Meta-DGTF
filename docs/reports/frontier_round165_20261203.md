# 前沿路线 · 第 165 轮：target=_blank 自动标签 1/1

## 任务

本地 fixture：
1. home2 点击 target=_blank 链接
2. 自动打开新标签
3. switch_tab index=1
4. probe #title
5. close_tab 回 home2

## 结果

- probe：Tab Form
- done：click/switch_tab/probe/close_tab
- 关闭后：HOME2
- 13.6s
- 1/1 = 100%（CI 20.7–100）

## 意义

不仅脚本 open_tab，浏览器自然产生的新标签也能被接管/关闭。

## 限制

- 本地 fixture；未测真实站点弹窗/多窗口
- 未测 target=_blank 后原窗口 JS 状态
- 标签索引依赖顺序