# AGI 生态闭环 · 第 58 轮：代码库工具 + 38 任务

## 1) 代码库只读工具

新增：

- read_file；
- search_code；
- list_files；
- repo_status；

安全：

- 路径限制在仓库内；
- 拒绝 .env/.access_token/.git/private key；
- 只读，不执行代码。

## 2) 代码库评测

新增 5 题 codebase：

```text
读取 APP_VERSION
搜索 def run
列出 src 文件
仓库最后 commit
读取 TOOLS 定义
```

结果：

```text
codebase: 5/5 = 100%
```

## 3) 总评测集

```text
33 旧任务 + 5 codebase = 38 任务
```

## 状态

```text
APP 2.16.437
warnings=[]
pending=0
余额 ¥4.50
```

## 测试

```text
37 passed
```