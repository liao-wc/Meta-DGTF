# 稳定性闭环 — 第5轮：V2 测试运行器抗管道悬挂

## 真实问题

- 完整 final_acceptance 卡在 v2_tests 子步骤。
- 根因风险：V2 测试子进程可能留下孙进程持有 stdout 管道；
  subprocess.run(timeout) 超时后的二次 communicate 会等待 EOF。
- 同时确认 tests_save_robust（210s）、tests_stage_thinking_registry（82s）属正常长测试。

## 修复

- scripts/run_v2_tests.py 增加 _run_capture：
  临时文件捕获 stdout/stderr，不再依赖管道 EOF；超时后不会二次阻塞。
- 测试 test_run_v2_tests_capture.py：2 passed。

## 验证

- V2 全套：79/79 PASS，1267 checks，SKIP1，579.5s。
- SA 全套：894 passed / 1 skipped / 0 failed（646s）。
- 能力矩阵：12/12 = 1.000。
- health warnings=[]。
- 余额 ¥8.73。

## 待处理

- 完整 acceptance 曾被我手动终止，acceptance 证据仍陈旧；
  可择机重跑（约15分钟）。
- 旧 MCP 进程仍需 DSH 重启加载 UTF-8/freshness。
- guard 剩余 low/med 外部自动化动作会自动结案。