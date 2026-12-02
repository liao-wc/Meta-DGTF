# AGI 生态闭环 · 第 72 轮：A5 n=50 + B6 多文件工程

## A5 官方 prompt 复测

```text
offset 450
n=50
exact:    1/50 = 2%
contains:17/50 = 34%
judge:   15/50 = 30%
```

说明：

- 使用官方 GRADER_TEMPLATE（DeepSeek 执行）；
- 该子集偏难，n=50 仍波动大；
- 与旧 judge n=400 的 58.2% 不可直接混合。

## B6 多文件工程

种子：

```text
pkg/mathx.py 只有 add
pkg/tests/test_mathx.py 需要 add + mul
before: 1 failed
```

App 工程 API 执行 8 步：

```text
list work → list pkg → read mathx
list tests → read test
write mathx (加 mul)
run tests work → run tests pkg
```

结果：

```text
agent_ok: true
after: 2 passed
```

## 状态

```text
APP 2.16.443
warnings=[]
pending=0
余额 ¥11.63
```

## 测试

```text
38 passed
```