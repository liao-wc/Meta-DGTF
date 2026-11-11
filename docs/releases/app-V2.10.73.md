# App V2.10.73（2026-11-11，PATCH · 暗色工作台与旧 DSH Agent 视图）

## 主题

画布回归暗色；Super Agent 输出复用之前 DSH Agent 整段会话视图；修复白底浅字。

## 改动

- canvas 变量由纯白改为 #08090A，运行区文字统一浅色，消除白边/白底浅字。
- Super Agent 输出直接复用旧 DSH Agent renderDshView 整段会话视图。
- 修复 self_check 自探针导致的 app_ok 误报。
- SA EML active 一致性忽略空 routes，general 类别不做 active 推荐。
- 隐藏重复的内嵌 DSH 面板。

## 验证

- App 全量验收：PASS
- 暗色背景：PASS
- 旧 DSH Agent 视图：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
