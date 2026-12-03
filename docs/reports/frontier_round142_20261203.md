# 前沿路线 · 第 142 轮：Django 15 文件迁移 1/1

## 任务

Django 5.0.14 中：
- 旧 django/utils/legacyutil.py 的 legacy_join
- 迁移到 django/utils/newutil.py 的 new_join
- 更新 15 个 utils 文件的 import 与调用
- 删除旧符号，全仓扫描 0 命中

## 结果

- before 未单独跑（测试在迁移前必失败）
- after=True
- 16 steps，84.4s
- 无回滚
- 1 passed
- 1/1 = 100%（CI 20.7–100）

## 意义

从 8 文件扩到 15 文件，验证跨多文件批量替换/迁移；
但仍为同一 Django 仓库、同构模式。

## 环境

APP 2.16.527
warnings=[]
pending=0
余额 ¥15.33