# 前沿路线 · 第 44 轮：18 文件迁移，12/12（批量替换工具）

## 前沿检索

- axm-edit：原子批量编辑，把 30 文件重构从 30 次调用压到 1 次；
- SWE Refactor Bench：迁移完整性审计；
- 结论：先加 replace_in_files 批量工具，再做 18 文件迁移。

## 新工具

replace_in_files：
- 参数 paths + old + new
- 先校验全部路径/读取，再统一替换（原子性）
- 单测发现并修复：不存在路径曾被静默跳过并修改其他文件
- 现在 path_missing 整体拒绝，不改任何文件
- 工具数 46

## 迁移结果

migrate_18files：
- 新模块 joinutil18.new_join
- replace_in_files 一次替换 17 个文件的 import 与调用
- 删除 compat.legacy_join
- 全仓库 legacy_join 匹配 0
- 9 steps，33.6s，1 passed

总池：12/12 = 100%（CI 75.7–100）
单例最多 18 文件

## 环境

APP 2.16.484
warnings=[]
pending=0
余额 ¥8.46