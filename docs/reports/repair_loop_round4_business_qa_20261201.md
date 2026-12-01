# 续作第4轮：学习闭环真实问答修复

## 发现的问题

- 真实请求：“总结当前项目学习闭环状态：失败教训、技能库、技能检索命中率”。
- 修复前：被 project_learning 的项目全貌分支截走，回答“359个Python文件…”。

## 修复

- xiaosa 增加 learning_loop_status 本地回答，早于 project_learning。
- 直接读取 failure_reflection / skill_lifecycle / lesson_remediation。
- 输出：失败教训、技能库、检索命中率/相关率、修复回执。
- 单测 test_xiaosa_learning_loop.py：1 passed。

## 修复后真实请求

- MS=846ms，status=done，owner=sa_self_kernel，backend=sa_core。
- 回答：
  学习闭环状态：失败教训 8 条（validated 8）；
  技能库 24 条（active 16 / candidate 3）；
  技能检索 24 次，命中率 1.000，相关率 1.000；
  修复回执 1 条（verified 1）。
- 零外部调用。

## 发布

- App 2.16.286。