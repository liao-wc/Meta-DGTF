# 第67轮：日志尾行读取（代码/单测，暂缓部署）

## 新能力

- “查看 x.log 最后 N 行”：
  - 行号 + 内容；
  - backend=local_fs，detail=tail；
  - 默认 20 行，上限 500。

## 测试

- chat_orchestrator：62 passed。
- 覆盖最后 3 行边界（不含第4行）。

## 状态

- App 2.16.370（运行上一版）；本轮不重启。
- 全套测试：960 passed / 0 failed（上一轮）。
- guard project_ok=True（仅低风险）。
- 待部署：指定行范围读取、日志尾行读取。