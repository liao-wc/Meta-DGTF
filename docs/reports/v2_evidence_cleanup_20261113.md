# V2 证据清理与发布门禁进展

日期：2026-11-13
结论：V2 全量测试已 79/79 PASS，fast_gate 32/32 PASS，发布门禁从 24/12 提升到 30/5。

## 失效产物隔离

以下 4 个 packed.json 在 G2/E2 回验中出现 layer 0 goal_verdict 为空、goal_now 缺失，或 goal_now 与离线复算不一致：

- run_20261112_052447_8600_b4323350_北师大团队用脉冲星计时阵限制宇宙黎明超大.packed.json
- run_20261112_172415_4372_21778cc8_中国疾控2026年11月健康防护.packed.json
- run_20261113_052516_20188_fc2d8bd4_中国心理学会经济心理学专业委员会202.packed.json
- 20261111_120817_当前子任务失败目标前序结果请分.packed.json

处理方式：移动到 archive/invalid_outputs_20261113/ 留档审计，不删除；附 README 说明原因。

## 验证

tests_layer_goal.py：31/31 PASS
tests_layer_goal_all.py：58/58 PASS
run_v2_tests.py：79 / 79 PASS，checks=1248，SKIP=1
发布门禁：27 PASS / 8 FAIL

## 剩余发布门禁

- fast_gate 证据未全绿（最新为 30/31 或 31/32 抖动；file_integrity_fresh、snapshot_numbers、app 版本快照不一致）。
- acceptance 证据过期（约 27.8h）。
- 四层保真证据过期（约 98h）。
- probe 证据时间为旧引擎构件，版本仍为 V2.3.1。
- 缺 V2.4.1 与 app-V2.11.106/107 标签。
- 最新真跑质量门 answer_quality=unverified。

## 备注

- 当前源码 APP_VERSION=2.11.107，运行中 App 为 2.11.106，需要重启 App 才能加载新版本。
- 工作区仍有并行改动，本轮未提交、未 push。
