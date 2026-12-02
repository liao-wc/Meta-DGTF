# 前沿路线 · 第 2 轮：结构化重构能力

## 前沿检索

- ts-mcp-server：结构化 refactor（rename/extract/move）；
- SWE-Edit：str_replace_editor 仍是主流编辑接口；
- 结论：纯文本编辑 + AST 结构工具组合最稳。

## 新能力

```text
read_function：按 AST 读取函数源码
move_function：函数跨文件移动 + re-export
```

## 阶段评测：requests 跨文件重构

```text
move_function truncate utils.py → compat.py
steps: 4
moved: true
removed_from_src: true
目标测试: 2 passed
```

发现：模型额外跑仓库自带测试，遇到 Python3.13 既有 doctest 失败，导致它误报目标未达成。

下一步：工程任务要传“目标测试文件”，避免全仓库测试噪声。

## 环境

```text
APP 2.16.450
warnings=[]
pending=0
余额 ¥8.68
```