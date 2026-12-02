# 前沿路线 · 第 36 轮：多文件仓库重构 5/5

## 前沿检索

- SWE-EVO：48 任务，平均 21 文件，874 测试/例；
- SWE-Refactor：真实仓库重构需编译+测试；
- 结论：扩展 requests 仓库到 5 个多文件用例。

## 结果（5/5）

- new_module_3files：3 文件，7 steps，30.6s ✅
- rename_3files：3 文件，11 steps，25.9s ✅
- feature_4files：4 文件，10 steps，22.4s ✅
- bugfix_3files：3 文件，12 steps，26.5s ✅
- rename_class_3files：3 文件，11 steps，46.1s ✅

总修改文件数 16；before=false，after=true；无回滚。

## 本轮修复的 3 个真 bug

1. 目标测试通过却因 max_steps 回滚
   → 测试通过即成功（2.16.479）
2. 工程任务硬编码 max_steps=16
   → 可配置 steps（2.16.480）
3. 路径敏感过滤 "token" 误杀 tokenize.py
   → 收窄为文件名级规则（2.16.481）

## 环境

APP 2.16.481
warnings=[]
pending=0
余额 ¥10.31