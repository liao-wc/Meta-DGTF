# 前沿路线 · 第 152 轮：Django 异构迁移 1/1

## 任务

Django 5.0.14 六个模块，六个不同旧符号：
- legacy_text / legacy_html / legacy_encoding
- legacy_dates / legacy_http / legacy_tree
均依赖 legacycore.legacy_norm

要求：
- 新建 newcore.norm(a,b)
- 各自改为 new_<mod>，调用 norm
- 删除 legacycore
- 全仓不再出现 legacy_norm / legacy_<mod>
- 目标测试：6 个 import + 结果断言 + 全仓扫描

## 结果

- after=True
- 12 steps，110.4s
- 无回滚
- 1 passed
- 1/1 = 100%（CI 20.7–100）

## 意义

不是“同一符号批量替换”，而是
6 个不同旧名 → 6 个不同新名 + 共享新核心的异构迁移。

## 环境

APP 2.16.538
warnings=[]
pending=0
余额 ¥11.01