# AGI 生态闭环 · 第 76 轮：真实仓库多文件改造 + 自动回滚

## B6 多文件真实仓库

仓库：

```text
psf/requests v2.32.3 完整副本
compat.py 追加 slugify
utils.py 追加 truncate
```

App 工程 API 执行 8 步：

```text
list work
read 测试
read compat
append_file compat
read utils
append_file utils
run_tests work
run_tests 测试文件
```

结果：

```text
before: 1 failed
after:  2 passed
agent_ok: true
```

## 安全：失败自动回滚

前一次多文件尝试失败（重写整个文件）：

```text
rolled_back: true
工作区恢复到执行前快照
```

这正是工程代理需要的安全门。

## 新增工具

```text
append_file：只追加、不重写
App 工具数 26
```

## 状态

```text
APP 2.16.445
warnings=[]
pending=0
余额 ¥9.89
```

## 测试

```text
38 passed
```