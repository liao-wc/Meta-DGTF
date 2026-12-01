# Meta-DGTF App V2.16.260

## 后端硬超时

- dispatch 每个后端增加硬超时（默认90s，ctx.backend_timeout_s 可调）。
- 超时记 backend_timeout 失败并继续降级链，避免单后端挂死整条链。
- attempts 增加 timeout 字段。
