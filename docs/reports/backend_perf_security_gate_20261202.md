# 后端生产性能/安全门（#3 深化）

## 新增

- `_backend_perf_check`：真实启动 server.py，10 次 `/api/items`；
  - 阈值：avg < 200ms，max < 800ms；
- `_backend_security_check`：扫描 eval/exec/os.system/subprocess/shell/pickle/yaml/DEBUG；
- 两门接入 `_delivery_quality`，全栈交付自动执行。

## 实测

```text
deliver-fullstack-obs：
backend_perf     PASS avg 12.2ms / max 16.4ms / n=10
backend_security PASS []
```

## 限制

- 性能是本地 in-process HTTP 基准，不是生产负载压测；
- 安全扫描是静态模式，不是完整 SAST/依赖漏洞扫描。