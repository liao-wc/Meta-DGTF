# 前沿路线 · 第 35 轮：3 文件仓库级重构 2/2

## 前沿检索

- SWE-EVO：长程多文件软件演化，现有 agent 多文件推理弱；
- SWE-Refactor：真实仓库重构，需编译+测试验证；
- 结论：用真实 requests 仓库做 3 文件协同任务。

## 评测

1) new_module_3files
- 新建 requests/slug.py
- utils.py 增加 build_url_slug
- api.py 增加 slug_url
- before=false，after=true，26.8s，9 steps

2) rename_3files
- urlutil.py normalize_name → slug_name
- utils.py/api.py 同步 import/调用
- before=false，after=true，22.9s，10 steps

结果：2/2 = 100%（CI 34.2–100）

## 修复的真 bug

此前：
- 目标测试已通过
- agent 继续跑到 max_steps
- r.ok=false → 整个工作区回滚 → 判失败

现在：
- 有目标测试时，以 after_ok 为准
- 测试通过即成功，不回滚

## 环境

APP 2.16.479
warnings=[]
pending=0
余额 ¥10.80