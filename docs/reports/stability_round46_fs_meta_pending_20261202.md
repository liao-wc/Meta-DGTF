# 第46轮：目录树/文件大小/修改时间（代码/单测，暂缓部署）

## 新能力（已实现）

- 目录树：列出 <dir> 目录树，最多2层/260行；
- 文件大小：<file> 多大 → B/KB/MB；
- 修改时间：<file> 修改时间 → 本地时间；
- backend=local_fs，detail=dir_tree/file_size/file_mtime。

## 真实问题与修复

- 目录树路径正则把中文“列出”误当路径 → 放宽空格并限 ASCII；
- “修改时间”被系统时钟能力抢先 → 文件元信息 hook 提前。

## 测试

- chat_orchestrator：54 passed。
- 覆盖目录树、文件大小、修改时间。

## 暂缓部署

- guard 仅剩 app_restart_hot；本轮不重启 App。
- 待上线：JSON 读写、自检重试、相关性修复、目录树/元信息。

## 状态

- App 2.16.355（运行上一版对话能力）。
- 最近全套：947 passed / 1 skipped / 0 failed。