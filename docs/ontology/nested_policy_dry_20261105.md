# 嵌套 policy 跳转零成本验证（2026-11-05）

命令：
- entry ascend；
- `DGTF_POLICY_PLAN=descend,ascend`；
- `DGTF_DRY_LAYERS=1`；
- route 0,1,both,all。

实际帧栈：
1. root ascend 执行 0→1；
2. 压入 descend（终点 0，清 1/0）；
3. descend 执行 1；
4. 在 descend 子帧内压入 ascend（终点 1，清 1）；
5. ascend 执行 0→1；
6. `policy_frame_return` ascend → descend；
7. descend 执行 0；
8. `policy_frame_return` descend → root；
9. root 执行 both→all。

executed：
`['0','1','1','0','1','0','both','all']`

边界：
- 零成本路由验证，不是语义质量；
- 真云嵌套返回未验证；
- 层保真由 dry view 替代，不能当真实层质量。

证据：docs/nested_policy_dry_latest.json。
