# dialectic 入口切换零成本验证（2026-11-05）

命令：
- 初始 `DGTF_DIALECTIC_ENTRY=descend`；
- `DGTF_ENTRY_PLAN=ascend`；
- `DGTF_DRY_LAYERS=1`；
- route 0,1,both,all。

实际：
- 先按 descend 入口执行固定前缀 `1→0→1`；
- `entry_queued ascend`；
- `jump_entry_variant descend→ascend`；
- 按 ascend 入口重新执行固定前缀 `0→1→0`；
- 然后 `both→all`；
- executed：
  `['1','0','1','0','1','0','both','all']`；
- goal：start_layers `['0','1','0']`，reached_end all。

边界：
- 零成本路由验证，不是语义质量；
- 真云未验证入口中途切换；
- 入口切换后旧前缀的结果被重新执行。

证据：docs/entry_switch_dry_latest.json。
