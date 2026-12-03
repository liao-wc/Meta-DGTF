# 前沿路线 · 第 122 轮：段落级 bbox↔目标 5/5

## 新能力

_far_bbox_map / _far_bbox_target_bind：
- 在 bbox 之前查找最近的引号目标名
- 支持真实 vision_ground 输出：
  定位到 “Submit”
  - bbox: x=..., y=..., width=..., height=...
- 两类 bbox 格式（x=/width= 与 (x,y,w,h)）
- 目标名归一化后与证据比对

已接入 multi_agent_run：
far_bbox_target_ok / far_bbox_target_errors

## 评测

1. “Submit” + Submit bbox → ok
2. “Submit” + Cancel bbox → mismatch
3. “Cancel” + Cancel bbox → ok
4. “Delete” 未在证据 → unknown_label
5. 无 bbox → ok

5/5 = 100%（CI 56.6–100）

## 发布

APP 2.16.518
warnings=[]
pending=0
余额 ¥18.65

## 限制

- “最近引号目标”启发式；无引号标签不绑定
- 多 bbox 段落只按位置顺序绑定
- 仍不校验 bbox 与图像像素真实内容