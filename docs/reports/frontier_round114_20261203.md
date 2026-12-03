# 前沿路线 · 第 114 轮：证据绑定 5/5

## 新能力

_evidence_bind(task, answer)：
- 必需文件必须出现在答案
- 引号目标必须出现在答案（可选）
- 任务要求像素/px 时答案必须含单位

已接入多智能体 post-retry 复检（文件+单位，目标可选）。

## 单元用例（确定性）

1. 正确：buttons.png Submit (162.5,219.5) px → ok
2. 错目标：buttons.png Cancel ... → missing_target:Submit
3. 缺单位：buttons.png Submit (162.5,219.5) → missing_unit
4. 错文件：任务 missing.png，答案 buttons.png → missing_file
5. 诚实否定：missing.png 的 Submit 不存在，无法给出像素坐标 → ok

5/5 = 100%（CI 56.6–100）

## 回归

多智能体 postcheck 重跑仍 1/1，未因新规则误杀。

## 发布

APP 2.16.508
warnings=[]
pending=0
余额 ¥20.74

## 限制

- 目标绑定依赖引号；无引号目标不检查
- 单位仅识别 像素/px/pixel
- 不校验数值真实性（只校验声明结构）