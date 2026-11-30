# SA 自主 mission：只读模板（Round 118，2026-11-30）

## 新增
```text
executor_port：
  ACTION_OPS 增加 list_dir；
  READ_ONLY_OPS=(read_file, list_dir)；
  read_file/list_dir 额外允许 docs/ 只读；
  其它动作路径仍限 tmp/、dgtf_memory/。

autonomy_templates：
  tmp_list：列 tmp 目录（只读）
  doc_read：读 App 验收文档（只读）
```

## 实测
```text
tmp_list mission：12.7s，done，steps_done=1，actions:ok
doc_read mission：10.3s，done，steps_done=1，actions:ok
```

## 边界
```text
只读模板不放行写/删除/编译；
普通模式未动。
```

## 当前
```text
App：2.16.174
warnings：[]
```