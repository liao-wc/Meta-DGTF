# 文件 Mission + 动作去重（2026-11-30）

## 新增
```text
inline planner：
  读取文件 <path> → read_file
  列出目录 <path> → list_dir

动作去重：
  同一意图重复动作只保留一次。
```

## 实测
```text
goal=读取文件 docs/reports/SA_FINAL_ACCEPTANCE_20261130.md 并总结前几行
max_steps=3，read-only

结果：
  status=done
  step=1
  stop_reason=budget_steps
  actions=1 条 read_file
  last_output=文档正文
```


## 追加实测：list_dir

```text
goal=列出目录 docs/reports
9.3s
status=done，step=1
actions=[{"op":"list_dir","path":"docs/reports"}]
last_output=README.md / SA_APP_CHAIN... / SA_HANDOFF...
```
## 说明
```text
修复前同一目标曾生成 2 条重复 read_file，执行 2 步；
去重后只执行 1 步。
```