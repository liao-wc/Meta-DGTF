# 第73轮：本地服务稳定 + fused 长跑仍未收敛

## 已修

- service.py 端口探测 SO_REUSEADDR=1；
- LLM/shim 用分离进程启动，8765/8772/8773 稳定；
- graph_decode 13/0；auto_mode 12/0；e2e 18/18；
- process_gate PASS。

## fused 尝试

- D0 deadline 300s→600s：一次运行 D0/D6 转 PASS（23/2）；
- 但本次全链运行：
  - C 组任务 wall=903s 超时，未落 packed；
  - seed 任务 600s 仍 running；
  - 实测 App 自动模式在该环境选 serial（非 B/fast），
    本地 0.5B 全链超出 900s 预算。
- 结论：fused 失败源自本地引擎模式选择/全链性能；
  非 SA 对话链路回归。

## 状态

- App 2.16.371，health warnings=[]。
- 全套 963/0、评测 36/36、selftest 626/0、p012 21/0、fast_gate 42/42。
- guard project_ok=True（低风险）。