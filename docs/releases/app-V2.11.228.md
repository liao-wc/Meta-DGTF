# App V2.11.228 发布说明

日期：2026-11-14
主题：STEM Chain-of-Thought 自动提示

## 实验

MMLU 100题：

direct : 85/100 = 85.0%

CoT    : 90/100 = 90.0%  (+5pp)

弱项提升：

college_mathematics       0/2 → 2/2

college_physics           1/2 → 2/2

college_chemistry         1/2 → 2/2

college_computer_science  0/2 → 1/2

## 改动

- server 新增 _maybe_cot_prompt；
- STEM/推理关键词任务自动加“先分步推理再给出最终答案”；
- 只回复/只读检查等任务不注入；
- worktree 验收结束恢复原隔离配置。

## 验证

本地任务实测：

计算 17*23 → 分步推理 → 最终结论 391

版本号 2.11.227 → 2.11.228。
