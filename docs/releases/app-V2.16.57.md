# App V2.16.57（2026-11-24）

## 失败驱动依赖修复
- 新增 failure_repair.py：从真实错误判断缺失 Python 模块、缺失可执行命令、网络失败或未知失败。
- Python 模块 → pip 安装到隔离目录并 import 验证；命令 → 已知映射走 winget user scope 并检查可执行文件；网络 → 重新探测。
- 实测：`ModuleNotFoundError: xmltodict` → pip 安装 xmltodict → import 验证通过 → skill 记录。
- 实测：`7z` 缺失 → 识别 winget 包 7zip.7zip，但安装需要更高权限，结果如实返回未完成。
- 新增 GET/POST /api/self/repair；聊天“修复失败/自动修复依赖”；官方大脑工具 repair_dependency；Self 能力 failure_repair。

## 边界
- 不伪装成功；winget 失败如实报告；未知错误不做破坏性尝试。