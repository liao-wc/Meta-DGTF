# 前沿路线 · 第 17 轮：步骤验收器与防作弊

## 前沿检索

- AstroAgentBench：独立外部 verifier 检查产物，validity 不够；
- LLM-as-Judge：按期望/可接受答案评估输出；
- 结论：目标步骤必须有显式成功标准。

## 新能力

- goal steps 支持 verify：contains / not_contains / regex / equals
- run_goal_loop 执行后校验；失败带反思重试；
- after 不通过 → blocked，需 resume。

## 安全漏洞与修复

发现：
- 重试提示中泄露 verify 字符串；
- 模型直接回显 ZZZ_UNIQUE，虚假通过。

修复：
- 重试提示不再包含验收串；
- 复测：不可能标准 → attempts=2，status=blocked，answer=42（未回显）。

## 验证

- 单测：verify_step 5 种断言
- 测试：40 passed

## 环境

APP 2.16.462
warnings=[]
pending=0
余额 ¥6.34