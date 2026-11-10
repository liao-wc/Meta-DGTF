# 版本与发布节奏

## 原则

默认只提交代码，不每次发版。版本号在批量发布时统一更新。

## 节奏

- 小改动：累计 10 次小改动，发布 1 个补丁版本
- 中版本：累计 5 个补丁版本，发布 1 个中版本
- 大版本：按里程碑单独发布 1 次
- 普通提交、UI 微调、文案修正：只提交，不发版、不更新版本文档
- 紧急安全/数据修复：可例外单独发版

## 日常提交约定

- 提交信息使用 feat/fix/perf/style/docs/chore
- 不修改 APP_VERSION、docs/app_version_latest.json、docs/releases/
- 发布时才统一更新版本号、发布说明、NAMING

## 发布检查

批量发布时再执行：

- scripts/app_release.py
- scripts/app_version_check.py
- scripts/app_full_check.py
- Super Agent / UI E2E
