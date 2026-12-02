# AGI 生态闭环 · 第 67 轮：真实 Bugfix 工程演练

## 演练

种子：

```text
calc.py: return a - b
test_calc.py: assert add(2,3)==5
before: 1 failed
```

agent_loop 自主执行 5 步：

```text
list_files
read_file calc.py
read_file test_calc.py
write_file calc.py → return a + b
run_tests
```

结果：

```text
agent_ok: true
after: 1 passed
returncode: 0
```

## 修复

- 沙箱工具路径兼容仓库相对/沙箱相对；
- 发布 2.16.441。

## 状态

```text
APP 2.16.441
warnings=[]
pending=0
余额 ¥2.24
```

## 测试

```text
38 passed
```

## 可复现

```text
scripts/engineering_bugfix_drill.py --run
```