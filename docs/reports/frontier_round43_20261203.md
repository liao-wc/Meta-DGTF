# 前沿路线 · 第 43 轮：迁移式任务 11/11（旧 API 消失）

## 前沿检索

- SWE Refactor Bench：20 个全仓库迁移，三阶段审计，520 次仅 28 次（5.4%）全过；
- 关键：只看测试通过会“blindness”（复制旧实现骗过测试）；
- 结论：必须验证“迁移真的发生”，即旧符号消失。

## 迁移任务（migrate_10files）

初始仓库：
- compat.py 定义 legacy_join
- 8 个模块 import 并调用 legacy_join
- 目标测试要求新 new_join 生效

要求：
1. 新建 requests/joinutil.py：new_join(a,b) = a + '/' + b
2. 更新 8 个模块 import/调用
3. 删除 compat.py legacy_join
4. 全仓库不再出现 legacy_join

## 结果

- before=false → after=true
- 23 steps，42.5s
- 旧符号全局扫描：0 匹配
- 1/1 = 100%

总池：11/11 = 100%（CI 74.1–100）

## 环境

APP 2.16.482
warnings=[]
pending=0
余额 ¥8.79