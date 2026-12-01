# 真实业务第7轮：外部链路与后端硬超时

## 外部链路实测

- dsh 隔离会话：ok，19.8s，cost=2，answer=OK。
- remote：ok，1.0s，cost=3，answer=REMOTE_FALLBACK。
- 12 后端注册，8 个当前 available。

## 发现的问题

- 强制降级链 __missing__ → deepseek_web 时，deepseek_web 超过120s无返回，
  单后端挂死会阻塞整条链。

## 修复

- backend_dispatch.dispatch 增加每后端硬超时（默认90s，ctx.backend_timeout_s 可调）。
- 超时：BackendResult(False, note=backend_timeout)，继续降级。
- attempts 增加 timeout 字段。
- 单测 test_backend_timeout.py：2 passed。
- App 2.16.260。

## 回归

- App 启动后真实对话：1001ms，status=done，owner=sa_self_kernel。
- 三链路状态答复正常。

## 结论

- 外部链路有可用后端与降级留痕；挂死后端不再拖死整条链。