# 边界证据矩阵

| 边界 | 证据 | 断言 | 状态 |
|---|---|---|---|
| P0 | scripts/test_ckpt_binding.py | pack.id+question 精确匹配；错问题/缺 id 拒绝 | pass |
| P1 | docs/big_spiral_multiresume_real_latest.json | 3 次同路线 descend，resume_of=1/2，未换路 | pass |
| P2 | docs/real_natural_stop_latest.json | rounds_run < rounds_cap；stop_reason 为自然停因，不是预算 | pass |
| P3 | docs/real_p3_switch_converge_latest.json | attempt1 检查点不停止；attempt2 状态换路并收敛停止 | pass |
| P4 | scripts/test_small_spiral_unfinished.py | unfinished_layers 写入；选路优先 dialectic | pass |
| P6 | docs/real_p6_fallback_latest.json | P6 不 resume，转 checkpoint_only 换路 | pass |
