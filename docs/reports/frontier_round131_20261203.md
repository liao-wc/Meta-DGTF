# 前沿路线 · 第 131 轮：裁剪验证容忍度 5/5

## 任务

对 _verify_ground_crop 做错位/扩大/错误目标测试：
- 正确 Submit bbox
- Cancel bbox 冒充 Submit
- 右移 40px 的 Submit bbox
- 空白区域
- 扩大 130x60 的 Submit bbox

## 结果

correct_submit → True ✅
cancel_bbox_as_submit → False ✅
shifted_40px → True ✅（容忍位移）
empty_region → False ✅
expanded → True ✅（容忍扩大）

5/5 = 100%（CI 56.6–100）

## 解释

裁剪验证是“区域内是否出现目标”的宽松判断：
- 能拒绝错误目标/空白
- 会接受位移/扩大（不校验 IoU）

这与它的用途一致（防止语义框错到完全无关区域），
不能当作 bbox 精度指标。

## 环境

APP 2.16.523
warnings=[]
pending=0
余额 ¥17.45