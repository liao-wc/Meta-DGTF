# 前沿路线 · 第 125 轮：bbox 像素级校验 5/5

## 新能力

vision_verify_bbox(path, bbox, target)：
- 按 bbox 裁剪图像区域
- 本地 VLM 判断裁剪区是否为目标
- bbox 越界返回 bbox_out_of_bounds
- 工具数：49

## 评测

1. Submit bbox + target Submit → match ✅
2. Submit bbox + target Cancel → 不匹配 ✅
3. Cancel bbox + target Cancel → match ✅
4. 空白区 (0,0,20,20) + Submit → 不匹配 ✅
5. 越界 bbox → error=bbox_out_of_bounds ✅

5/5 = 100%（CI 56.6–100）

## 过程

首次 1/5：crop_save_failed，定位为 vision.py 未导入 time
补导入后 5/5。

## 发布

APP 2.16.520
tools=49
warnings=[]
pending=0
余额 ¥18.14

## 限制

- 紧裁剪可能导致文字被切边；未做 padding 重试
- 只验证“区域是否含目标”，不验证 bbox 精度（IoU）