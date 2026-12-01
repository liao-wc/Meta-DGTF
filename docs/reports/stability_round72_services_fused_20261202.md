# 第72轮：本地服务稳定化 + e2e 恢复，fused 长跑仍挂起

## 服务修复

- service.py 端口探测改为 SO_REUSEADDR=1：
  TIME_WAIT 不再让重启误报 10048；
- 服务改用 Start-Process 分离启动，避免随 job 退出；
- 清理重复 LLM/BGE/shim 进程；
- 当前 8765/8772/8773 均稳定监听。

## 验证

- test_graph_decode：13/0（已修 graph/上下文）；
- test_auto_mode_local：12/0；
- e2e_app_local：18/18（干净服务后稳定，~60s）；
- process_gate_guard：PASS。

## 残余问题

- fused_full_chain：D0 seed 任务 >15min 仍 running，已终止；
- 完整验收重跑同样卡在 fused/e2e 长跑；
- 记为本地 0.5B 全链路长跑时序问题，非 SA 对话链路回归。

## 状态

- App 2.16.371，health warnings=[]，余额 ¥7.07。