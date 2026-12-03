# 前沿路线 · 第 120 轮：bbox 证据一致性 5/5

## 新能力

_bbox_map / _bbox_evidence：
- 解析 bbox:(x,y,w,h) 与 x=/y=/width=/height= 两种格式
- 最终答案的 bbox 元组必须在子任务证据中出现
- 不一致 → bbox_ok=false + bbox_missing

已接入 multi_agent_run 返回值。

## 评测

1. x/y/w/h 与证据一致 → ok
2. width/height 互换（23/93）→ 失败
3. bbox (1,2,3,4) 未在证据 → 失败
4. 无 bbox → ok
5. bbox (116,208,93,23) 与 x=... 数值等价 → ok

5/5 = 100%（CI 56.6–100）

## 发布

APP 2.16.516
warnings=[]
pending=0
余额 ¥18.91

## 限制

- 仅做元组一致性，不校验 bbox 与目标是否对应
- 不处理单位换算/坐标缩放