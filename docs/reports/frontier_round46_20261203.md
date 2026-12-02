# 前沿路线 · 第 46 轮：多页浏览器任务 1/1

## 前沿检索

- MMInA：多跳多模态 Web agent 基准，1050 个真实任务；
- 结论：从单页表单升级到多页导航链。

## Fixture

scripts/fixtures/web_task/multi/
- index.html：输入 name → 提交跳转 dashboard.html?name=...
- dashboard.html：显示 WELCOME:<name> → Next → result.html?name=...
- result.html：显示 RESULT:<name>:done

## 评测

browser_sequence：
- type #name = SA_AGENT
- click #submit
- wait 1.2
- click #next
- wait 1.2

结果：
- ok=true
- 12.3s
- done=[type,click,wait,click,wait]
- URL result.html?name=SA_AGENT
- 文本 RESULT:SA_AGENT:done
- http server 已关闭

browser_multipage：1/1 = 100%（CI 20.7–100）

## 环境

APP 2.16.484
warnings=[]
pending=0
余额 ¥8.39