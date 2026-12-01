# 第17轮：跨会话记忆写入闭环

## 新增能力

- 用户说「请记住：…」自动写入 dgtf_memory/self/learning_facts.json。
- 事实清洗：剥离「只回复收到/请回答」等指令句，只保留事实。
- 新会话通过 memory_search 注入召回（用户域记忆阈值放宽）。

## 真实 E2E

- 会话 A：请记住：我的项目代号是蓝鲸七号。只回复收到。
  → executor=sa_direct，backend=local_memory，
    回答「已记住：我的项目代号是蓝鲸七号」
- 会话 B（全新 session）：我的项目代号是什么？只回答代号。
  → executor=sa_direct，backend=remote，
    回答「蓝鲸七号」  ✅
- 验证后已清理测试记忆，避免污染真实长期记忆。

## 回归

- 对话/编排针对性测试：21 passed。
- fast_gate：42/42 PASS。
- 最近全套：914 passed / 1 skipped / 0 failed。
- App 2.16.330，health warnings=[]，余额 ¥19.33。

## 当前单 SA 对话闭环

- 纯对话 / 多轮记忆 / 跨会话长期记忆。
- 本地文件/统计/查找/最新文件、python 算术、git 命令。
- remote 快速路由 + 规则兜底 + 总调度日志。
- DSH 复杂任务独立会话（禁止主会话污染）。