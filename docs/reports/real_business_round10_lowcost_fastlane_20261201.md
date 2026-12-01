# 真实业务第10轮：低成本链路与 unified 快车道

## 发现的问题

- unified run 的 1+1 被路由到 mission 后端：
  耗时4.2s/30.7s，cost=1，返回系统状态报告而不是2。
- 简单确定性任务不应产生后端花费或错误路由。

## 修复过程

- 264：在 impl 内加算术快车道；未生效。
- 265：修正 _sid 初始化顺序；仍未生效。
- 266：加调试日志，确认请求未进入该分支。
- 268：在 /api/super_agent/unified/run 路由最前端直接拦截算术任务。

## 验收

- 请求：1+1
  MS=2841，fast_lane=local_arithmetic。
  owner=sa_self_kernel，backend=fast_local，final=2。
- 热调用：2+2
  MS=737，fast_lane=local_arithmetic，final=4。
- health warnings=[]。
- 不再创建 mission、不再调用 paid backend。

## 余额

- 约 ¥4.10，仍高于阈值 ¥1。