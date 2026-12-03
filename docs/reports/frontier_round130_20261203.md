# 前沿路线 · 第 130 轮：grounding 自校验 4/4

## 新能力

_verify_ground_crop(path,target,bbox)：
- 裁剪 bbox
- 本地 VLM 判断目标是否在裁剪区内

集成到 ground_image 的 VLM 路径：
- bbox 标注 verified=true/false
- verified=false 时尝试 OCR 回退

## 评测

1. 正确 Submit bbox → True ✅
2. 空白 bbox → False ✅
3. 正确 Cancel bbox → True ✅
4. 越界 bbox → False ✅

4/4 = 100%（CI 51.0–100）

## 发布

APP 2.16.523
warnings=[]
pending=0
余额 ¥17.45

## 限制

- VLM 验证本身也会误判（小样本未测）
- 回退仅 OCR；OCR 也失败时仍返回未验证 VLM 框
- 未把 verified 结果纳入最终证据链