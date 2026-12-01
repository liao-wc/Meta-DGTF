# 第60轮：Python 文件结构大纲（AST，代码/单测，暂缓部署）

## 新能力

- “列出 x.py 的函数/类/方法/结构/大纲”：
  - AST 解析；
  - 类、方法、顶层函数及行号；
  - backend=local_ast，不依赖 remote。

## 测试

- chat_orchestrator：60 passed。
- 覆盖 class/方法/函数与行号输出。

## 状态

- App 2.16.368（运行上一版）；本轮不重启。
- 全套测试：958 passed / 0 failed（上一轮）。
- guard project_ok=True（仅 app_flapping 低风险）。
- 待部署：项目概况增强、Python 结构大纲。