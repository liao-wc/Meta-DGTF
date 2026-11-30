# 目标第2轮收尾：稳定与效率

## 用户对话链路

- unified local_only 对话：约4.9秒完成。
- 小SA 自身对话：约5.9秒完成。
- DSH 本对话：GUI 标题优先 + pin 校验 + 归档兜底。

## 串/并/串并

- hybrid_exec 分段调度：只读并行、写操作串行屏障、顺序保持。
- 3 条只读动作并行实测接口 384ms（原84s）。

## 后端选择

- 不再所有任务都交给 DSH。
- 本地简单动作优先 actions/engine/mission；DSH 仅适配任务与兜底。

## 稳定性

- watchdog tick：44s -> 2.2s（cooldown）/3.6s（执行）。
- DSH 忙时快速 rpc_busy，不再堆死20秒。
- 热话题失败10分钟退避，无重试风暴。
