# 前沿路线 · 第 45 轮：本地浏览器表单任务 1/1

## 目的

- 之前浏览器评测多为 fetch/OCR 点击；
- 本轮做 OSWorld 类“填写→提交→验证”任务。

## 实现

- 本地页面 dgtf_memory/evals/web_task/index.html
- Python http.server 127.0.0.1:8899
- 复用 browser_sequence：
  - type #name = SA_AGENT
  - type #email = sa@example.com
  - click #submit
  - wait 1s
- 校验页面出现 SUBMITTED:SA_AGENT:sa@example.com:engineer

## 结果

- ok=true
- 11.5s
- done=[type,type,click,wait]
- 页面文本命中
- http server 已关闭，无残留

browser_task_local：1/1 = 100%（CI 20.7–100）

## 环境

APP 2.16.484
warnings=[]
pending=0
余额 ¥8.44