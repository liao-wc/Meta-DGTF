# 通用 Mission：读取最新报告（2026-11-30）

## 新增
```text
inline planner：
  目标含“读取最新/最近+报告/文档/验收”时，
  自动找 docs/reports 最新 .md，生成 read_file。

read_file/list_dir：
  detail.output 返回正文/目录项，
  Mission last_output 不再只有 note。
```

## 实测
```text
goal=读取最新验收文档并总结前几行
  无 template/actions
  12.4s
  status=done，steps_done=1
  last_note=actions:ok
  last_output 输出最新报告正文
```

## 当前
```text
App：2.16.175
warnings：[]
```