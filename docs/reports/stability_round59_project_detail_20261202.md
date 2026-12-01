# 第59轮：项目概况增强（本地事实 + remote 解释）

## 新能力（代码/单测，暂缓部署）

- 用户询问“项目架构/模块/技术栈/详细/原理/组成”时：
  1) 本地读取 README/目录/发布/报告形成事实；
  2) remote 基于事实解释，不编造未提供事实；
  3) backend=local_project_remote。
- 普通“介绍项目”仍走纯本地 local_project，0.35s。

## 测试

- chat_orchestrator：59 passed。
- 覆盖：本地概况、远程增强（monkeypatch）。

## 状态

- App 2.16.368（运行上一版）；本轮不重启。
- 全套测试：958 passed / 0 failed（上一轮）。
- guard：project_ok=True（仅 app_flapping 低风险）。