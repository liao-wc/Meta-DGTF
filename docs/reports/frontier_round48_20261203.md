# 前沿路线 · 第 48 轮：双符号迁移 13/13

## 前沿检索

- Copilot Agent Mode 迁移研究：迁移覆盖率 ≠ 行为正确；
- 结论：测试必须同时验证新 API 生效 + 旧符号消失。

## 新用例 migrate_dual_10files

初始：
- compat.py 定义 legacy_join / legacy_split
- 8 个模块 import 并调用两者
- 目标测试要求 new_join / new_split

要求：
1. 新建 textutil2.py：new_join(a,b)=a+'/'+b，new_split(v)=v.split('/')
2. 更新 8 个模块 import 与调用
3. 删除 compat 旧定义
4. 全仓库不再出现 legacy_join / legacy_split

## 结果

- before=false → after=true
- 12 steps，37.3s
- 旧符号全局扫描 0
- 1/1

总池：13/13 = 100%（CI 77.2–100）

## 环境

APP 2.16.484
warnings=[]
pending=0
余额 ¥7.39