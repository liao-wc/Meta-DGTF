# Planner 补证提示 A/B（2026-11-28）

## 设计

同一个文件补丁任务，分别给 planner 传入：

- with_hints：带“运行时关键层缺失/补证据动作”
- no_hints：不带提示

## 结果

```text
with_hints：tool=file_read，args.path=tmp/planner_ab.txt
no_hints：tool=file_read，args.path=tmp/planner_ab.txt
changed：false
```

## 发现

- 该任务 planner 先选择 file_read 取证，提示没有改变首个动作。
- 首次调用曾返回瞬时 HTTP 400；现已给 planner 加一次自动重试，复跑稳定。

## 结论

```text
提示已进入 planner system，但本次任务的动作选择未变
需要更接近“首轮工具选错”的真实任务才能测出提示增益
```

## 复现

`scripts/planner_hint_ab.py`