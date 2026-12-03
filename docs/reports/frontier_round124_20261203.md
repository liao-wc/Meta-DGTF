# 前沿路线 · 第 124 轮：一目标多 bbox 5/5

## 新能力

_far_bbox_multi_map / _far_bbox_multi_bind：
- 同一目标名下的多个 bbox 收集为集合
- 与证据集合比较（顺序无关）
- 多一个/少一个/未知目标 → 失败

已接入 multi_agent_run：
far_bbox_multi_ok / far_bbox_multi_errors

## 评测

1. Submit 两个 bbox，顺序互换 → ok
2. Submit 多出第三个 bbox → mismatch
3. Submit 少一个 bbox → mismatch
4. Delete 未在证据 → unknown_label
5. 无 bbox → ok

5/5 = 100%（CI 56.6–100）

## 发布

APP 2.16.519
warnings=[]
pending=0
余额 ¥18.40

## 限制

- 集合匹配丢弃顺序信息
- 仍不校验 bbox 与像素真值/目标语义