# 前沿路线 · 第 59 轮：审计导出 UI

## 新能力

/autonomy 页面新增：
- 目标审批（查看）
- 下载MD
- 下载CSV

JS downloadAudit(fmt)：
- fetch /api/agent/goals?action=audit&format=md|csv
- Blob + <a download> 触发浏览器下载
- 页面显示 downloaded <fmt> count=<n>

## 验证

- APP 2.16.488
- PAGE_BTN: downloadAudit/下载MD/下载CSV 均存在
- audit md 返回 format=md，count=3
- health=[]，pending=0

## 兼容性

- 修改 server.py 时曾在 Python 字符串里误插双引号导致语法错误，已转义修复并编译通过

## 环境

APP 2.16.488
warnings=[]
pending=0
余额 ¥4.26