# AGI 生态闭环 · 第 60 轮：A3 陌生代码库 + A4 官方 grader

## A3 陌生大型代码库

- 下载 psf/requests v2.32.3；
- 5 个外部代码库任务：
  - api.py def get；
  - models.py class Response；
  - sessions.py class Session；
  - exceptions.py class RequestException；
  - 列出 src/requests；
- 结果：5/5 = 100%。

## A4 官方 grader

- 使用 OpenAI simple-evals 官方 GRADER_TEMPLATE；
- DeepSeek 执行（非官方模型）；
- 对 n=400 前 20 条重判；
- 与旧 judge 对比：

```text
agreement: 20/20
old yes:  17/20
new yes:  17/20
```

## 评测集

```text
44 任务 = 33 旧 + 5 codebase + 1 browser + 5 external
codebase 5/5
browser 1/1
codebase_external 5/5
```

## 可复现

- scripts/fetch_public_repo.py；
- 公开仓库拉取到 dgtf_memory/evals/repos。

## 状态

```text
APP 2.16.438
warnings=[]
pending=0
余额 ¥3.78
```

## 测试

```text
37 passed
```