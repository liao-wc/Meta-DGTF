# Meta-DGTF App V2.16.156

## 修复

- `dsh_web` 假警告：DSH 忙时 RPC 超时被误判为 Web 不可达。
- health 探测增加持久化 DSH URL 端口兜底，绕过 FASTFAIL 黑名单。
- 端口可连但 RPC 超时 → `state=rpc_busy`，不计 `dsh_web` 警告。
- 只有 base 为空或端口不通才报 `dsh_web`。

## 实测
```text
base=http://127.0.0.1:63262
port_ok=true
state=rpc_busy
rpc=TimeoutError: timed out
```