# 目标第15轮：5轮稳定性 soak

- 5 轮循环，0 错误，总耗时 15189ms。
- 动作快车道：79–85ms，全部 ok，owner=sa_fast_lane。
- coverage：12/12 effective。
- DSH 消息：25ms，全部返回5条归档消息。
- 小SA 消息：52–55ms。
- health：4轮14–50ms，1轮7926ms（full health outlier），warnings始终[]。
- 结论：局域网/本地链路稳定；DSH Web RPC仍忙，归档兜底稳定。