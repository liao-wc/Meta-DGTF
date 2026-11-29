# Meta-DGTF App V2.16.159

## 修复

- DSH 端口漂移自愈：持久化 base 端口不通时，health 探测强制重扫；
- 扫描阶段 RPC 判据 1.2s 易误判，新增 http 候选 8s 复验；
- 复验成功自动写回 `dgtf_memory/dsh_web_url.txt`。

## 实测
```text
把 dsh_web_url.txt 改回旧端口 63262：
  PROBE state=ok
  base=http://127.0.0.1:49597
  FILE_AFTER=http://127.0.0.1:49597
```