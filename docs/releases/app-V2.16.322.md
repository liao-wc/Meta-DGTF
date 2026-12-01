# Meta-DGTF App V2.16.322

## 安全命令本地执行

- allowlist：git status/diff --stat/log -1/rev-parse/branch，仓库内 python 脚本。
- 拒绝 shell 元字符与任意命令；超时15s。
- 这类任务不再依赖 DSH。
