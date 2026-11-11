# App V2.11.11（2026-11-11，PATCH · 文件与版本确定性）

## 改动

- mission worker 增加文件读取确定性处理。
- 支持相对/绝对路径及 .md/.txt 后缀补全。
- 增加 App 版本检查确定性处理。
- 文件读取与版本检查零模型调用。

## 验证

- 读取README第一行：PASS
- 当前 App 版本：2.11.11
- file_reader 步骤：PASS
- version_check 步骤：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
