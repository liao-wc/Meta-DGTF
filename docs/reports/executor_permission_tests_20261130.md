# 执行器权限测试更新（Round 152，2026-11-30）

## 背景
```text
read-only 现在允许纯只读 run_cmd（版本查询 / git status 等），
拒绝 py_compile 等会写文件的命令。
原测试仍断言“所有 run_cmd 都被拒绝”，需同步语义。
```

## 更新
```text
test_read_only_allows_safe_run_cmd：
  python --version → 允许
test_read_only_blocks_mutating_run_cmd：
  python -m py_compile → 拒绝 read_only
```

## 结果
```text
python -m pytest dgtf_super_agent/tests/test_executor_permission.py -q
5 passed, 1 warning in 0.51s
```

## 当前
```text
App：2.16.175
warnings：[]
```