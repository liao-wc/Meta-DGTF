# 第66轮：指定行范围读取（代码/单测，暂缓部署）

## 新能力

- “读取 x.md 第 2 到 4 行”：
  - 行号 + 内容；
  - backend=local_fs，detail=read_range；
  - 越界明确报错。

## 测试

- chat_orchestrator：61 passed。
- 覆盖行范围边界（不含第1/5行）。

## 状态

- App 2.16.370（运行上一版）；本轮不重启。
- 全套测试：960 passed / 0 failed（上一轮）。
- guard project_ok=True（仅低风险）。
- 待部署：指定行范围读取。