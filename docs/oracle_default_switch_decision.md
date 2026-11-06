# oracle 默认切换决定

用户于本轮明确授权：默认切换，允许基于 10,000 真实场景仿真 + 4 例真实运行。

因此 CLI 默认 selector 改为：

dgtf_oracle_fused

保留回退：

--selector heuristic
--selector dgtf_oracle
--selector portfolio

约束：

- 该决定是用户授权，不是统计显著证明。
- 历史旧包仍逐个审计，不因默认切换而冒充通过。
- 人工签署仍单独记录。
