# 自主套件幂等性修复（2026-11-29）

## 问题

```text
套件 fixture tools/sa_suite_probe.py 保留上一轮补丁状态，
本轮“写运行探针”后“修补探针”old 匹配数=0，
导致 [suite] 修补探针 失败，套件 6/7。
```

## 修复

```text
autonomy_real_suite.main() 启动先删除：
  tools/sa_suite_probe.py
  docs/reports/sa_suite_note.md
保证每次从干净 fixture 开始。
```

## 复验

```text
套件：7 / 7
（6 done + 1 预期 failed）
```