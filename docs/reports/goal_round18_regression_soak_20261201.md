# 目标第18轮：核心回归 + 10轮 soak

## 回归测试

- 23 passed：xiaosa/continuity/feedback/hybrid/dsh priority/planned actions/test tab guard/backend ownership。
- 修复 hybrid 并行测试的墙钟抖动：改为验证 max_active>=2 的真实并发。

## 10轮 soak

- 0 错误，0 warnings，总耗时27710ms。
- health：12–162ms。
- actions 快车道：75–241ms，10/10 ok。
- coverage：12/12 effective。
- DSH 本对话：22–256ms，全部归档兜底 3 条。
- App 2.16.225，pythonw 无控制台。

## 剩余

- coverage 接口偶发 5.9s，可做缓存。
- DSH GUI Web RPC 仍忙。