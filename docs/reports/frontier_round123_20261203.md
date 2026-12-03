# 前沿路线 · 第 123 轮：多 bbox/多目标顺序 5/5

## 任务

验证 _far_bbox_target_bind 在真实多目标输出下：
“Submit” + bbox
“Cancel” + bbox
两目标同一段落/多段

## 结果

1. 两目标坐标正确 → ok
2. 两目标坐标互换 → mismatch
3. “Delete” 未在证据 → unknown_label
4. 只报 Submit → ok
5. bbox 在无目标前缀 → 不绑定 → ok

5/5 = 100%（CI 56.6–100）

## 结论

无需改代码：现有“最近前置引号目标”启发式在多目标顺序下成立。

## 局限

- 仍不处理“一个目标多个 bbox”或“bbox 在目标前”的格式
- 多目标共用一段无引号标签仍会漏绑

## 环境

APP 2.16.518
warnings=[]
pending=0
余额 ¥18.65