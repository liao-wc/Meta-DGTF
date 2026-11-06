# P5 人工/外部正式评审包

状态：有条件通过；已按评审意见补充“细粒度证据矩阵”，待人类最终确认。

细粒度证据矩阵：docs/boundary_evidence_matrix.json / docs/boundary_evidence_matrix.md

## 评审范围

1. 固定入口/起点/前缀/终点契约。
2. 四层状态驱动跳转。
3. 小螺旋最少圈数/目标完成停/上限 unfinished。
4. 大螺旋 checkpoint、paused/resume、P6 无快照回退。
5. 状态选路（可顺序/乱序/重复）。
6. 活真跑：首条检查点 → 状态换路 → 第二条收敛停止。

## 关键证据

- docs/real_p3_switch_converge_latest.json
- docs/real_natural_stop_latest.json
- docs/real_deferred_stop_latest.json
- docs/big_spiral_multiresume_real_latest.json
- docs/real_p6_fallback_latest.json
- docs/route_selector_simulation_latest.json
- docs/boundary_matrix_simulation_latest.json
- docs/验收报告_DGTF_灵魂注入_阶段4_20261105.md

## 自动验收

离线验收 107/107；保真门禁 247/247；Claims Audit PASS；App 2.3.15。

最新补充：真实场景批量仿真（395 个真实 pack 特征 → 10,000 场景）fused 99.82% vs heuristic 91.29%，配对差 +8.54pt，95% CI > 0。

## 人工需确认

- [x] 停止语义是否接受“终点=检查点，收敛/解决才停”
- [x] paused/resume 与 P6 回退是否符合预期
- [ ] 状态选路是否接受启发式评分
- [x] 活真跑 P3 证据是否足以代表
- [ ] 是否允许标记目标 complete

## 结论

在人类签署前，目标保持 active；AI 不替代评审签字。
