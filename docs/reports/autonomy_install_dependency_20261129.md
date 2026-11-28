# SA 自主安装软件依赖（2026-11-29）

## 目标

```text
1. 运行命令：python -m pip install --user --quiet cowsay
2. 运行命令：python -c "import cowsay; print('COWSAY_IMPORT_OK')"
```

## 结果

```text
自主安装依赖：done，attempts 1
验证依赖导入：done，attempts 1

直接验证：
python -c "import cowsay; print('COWSAY_IMPORT_OK')"
→ 0，COWSAY_IMPORT_OK
```

## 意义

```text
SA 不只是使用现有工具：
它能通过自主循环实际下载并安装依赖，再用独立命令验证导入；
DNT 把这些步骤记为机器可核验证据。
```