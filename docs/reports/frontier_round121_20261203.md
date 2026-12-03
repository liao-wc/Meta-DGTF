# 前沿路线 · 第 121 轮：bbox↔目标绑定 5/5

## 新能力

_bbox_target_map / _bbox_target_bind：
- 解析“目标名 + bbox”两种格式：
  Submit bbox: x=..., y=..., width=..., height=...
  Cancel bbox (x,y,w,h)
- 标签归一化（复用 _norm_label）
- 最终答案的每个目标 bbox 必须与证据一致

已接入 multi_agent_run：
bbox_target_ok / bbox_target_errors。

## 评测

1. Submit bbox 正确 → ok
2. Submit 用 Cancel 的 bbox → mismatch
3. Cancel bbox 正确 → ok
4. Delete 未在证据 → unknown_label
5. 无 bbox → ok

5/5 = 100%（CI 56.6–100）

## 发布

APP 2.16.517
warnings=[]
pending=0
余额 ¥18.74

## 限制

- 只解析“标签紧邻 bbox”格式；证据中标签在前、bbox 在后的远距离格式未绑定
- 仍不校验 bbox 与图像真实内容