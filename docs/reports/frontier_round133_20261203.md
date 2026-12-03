# 前沿路线 · 第 133 轮：grounding 验证失败修复 4/4

## 新能力

_verify_or_repair_crop(path,target,bbox)：
1. 先裁剪验证 bbox
2. 失败时扩大 bbox（每边 40%，最少 20px）再验
3. 成功则返回扩大后的 bbox + repaired=true

已集成到 ground_image 的 VLM 路径：
- verified=false → 先 repair
- repair 失败再 OCR 回退

## 评测

1. 正确 bbox → ok，repaired=false ✅
2. 空白 bbox (0,0,20,20) → 失败 ✅
3. 偏移 bbox (90,190,40,20) → 扩大后命中，repaired=true ✅
4. Cancel bbox 冒充 Submit → 扩大仍是 Cancel，失败 ✅

4/4 = 100%（CI 51.0–100）

## 发布

APP 2.16.525
warnings=[]
pending=0
余额 ¥16.88

## 限制

- 修复只靠“扩大”，可能把邻近错误目标包含进来
- 仅一次扩大，未做多次/自适应
- verified=true 仍可能误判