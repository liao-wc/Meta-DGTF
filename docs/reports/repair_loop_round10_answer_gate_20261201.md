# 续作第10轮：答案门数字锚真实修复

## 问题来源

- 待修提案：真跑答案门禁 relevance 误判——正文含 49.4 却判数字锚未命中。

## 根因

- 引擎版 answer_gates 已有数值归一修复。
- SA port 版仍用 `anchor in answer` 子串比较：
  30 会误命中 300；三十万/300000/全角/小数会误杀。

## 修复

- 同步数值归一 helper 到 dgtf_super_agent/src/dgtf_v2_port/answer_gates.py：
  中文数字、万/亿、全角、千分位、小数。
- 新增 port 回归测试 3 passed。
- 新增 port/引擎一致性测试 1 passed。
- 教训 lesson-faf11fd5864ac52b → validated。
- 技能 skill-ac0164e5b7 → active。

## 发布

- App 2.16.291，health warnings=[]，余额 ¥18.56。