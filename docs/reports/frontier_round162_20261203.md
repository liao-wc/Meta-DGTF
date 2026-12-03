# 前沿路线 · 第 162 轮：多标签表单 1/1

## 任务

本地 fixture：
1. home 打开 tabform.html 新标签
2. switch_tab 到新标签
3. 输入 #name=SA_TAB
4. 点击 #submit
5. probe #out
6. close_tab 回 home

## 结果

- probe：HELLO:SA_TAB
- done：open/switch/type/click/probe/close 全齐
- 关闭后：Home
- 15.6s
- 1/1 = 100%（CI 20.7–100）

## 意义

多标签不仅是切换/读取，还能在非活动标签里完成输入与提交。

## 限制

- 仍是本地静态 fixture
- 未测表单校验/弹窗/多标签并发提交
- 选择器绑定固定 id