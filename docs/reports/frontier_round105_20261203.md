# 前沿路线 · 第 105 轮：VLM 视觉验证 3/3

## 任务

对按钮裁剪图做 yes/no 校验：
1. Submit 裁剪 → "Does this button say Submit?" 期望 yes
2. Submit 裁剪 → "Does this button say Cancel?" 期望 no
3. Cancel 裁剪 → "Does this button say Cancel?" 期望 yes

## 结果

- submit_yes → "Yes."（9.9s）
- submit_no → "No."（9.7s）
- cancel_yes → "Yes."（9.3s）
- 3/3 = 100%（CI 43.8–100）
- 本地 VLM：llama_mtmd / Qwen2.5-VL-3B

## 意义

- VLM 不仅能读字，还能对“是否匹配目标”做 yes/no 判断
- 可作为点击前的视觉门控

## 局限

- 仅 3 个简单按钮裁剪，未覆盖遮挡/多语言/图标按钮
- 不是完整视觉决策策略，只是验证能力

## 环境

APP 2.16.503
warnings=[]
pending=0
余额 ¥21.73