# 工程 Bugfix 演练

- before: 1 failed
- steps: 5 (list/read/read/write/run_tests)
- after: 1 passed
- agent_ok: true

## 答案

已修复 dgtf_memory/evals/work/bugfix/calc.py 中的 bug：add 函数原本写成 return a - b，改为 return a + b。运行 pytest 结果：1 passed。
