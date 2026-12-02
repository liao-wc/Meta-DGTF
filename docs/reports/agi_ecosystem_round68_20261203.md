# AGI 生态闭环 · 第 68 轮：App 工程任务 API + Feature 演练

## App 入口

```text
/api/agent/loop/engineer?q=...
本地任务：工程任务/工程修复/沙箱编程
```

## Feature 演练

种子：

```text
calc.py 只有 add
test 需要 add + mul
before: 1 failed
```

App API 工程代理执行 5 步：

```text
list_files
read_file calc.py
read_file test_calc.py
write_file 新增 mul
run_tests
```

结果：

```text
agent_ok: true
after: 2 passed
returncode: 0
```

## 状态

```text
APP 2.16.442
warnings=[]
pending=0
余额 ¥2.19
```

## 测试

```text
38 passed
```