# 续作第5轮：学习动作真实执行与自检隔离

## 真实业务动作

- “运行一次学习闭环自检”：PASS，992ms，本地执行。
- “处理复发修复”：最初返回待处理1条/resolved0。

## 发现的问题

1. 自检脚本未隔离 lesson_remediation 路径，合成 lesson 泄漏到生产 remediation 队列。
2. 同一 lesson 的 remediation 在 resolved 后再次复发会追加重复 ID。

## 修复

- selfcheck 同时隔离 lr.REMEDIATIONS / lr.RECEIPTS。
- open_remediation 同 lesson 复用单行并重置，不追加重复 ID。
- 清理生产合成行与重复行（均有备份）。
- 单测 test_lesson_remediation.py：1 passed（含复用断言）。

## 复验

- 自检重跑不再写生产 remediation。
- 生产 remediation：1 行，status=resolved。
- “处理复发修复”：待处理0，ok=True。

## 状态

- App 2.16.287，health 预期 warnings=[]。