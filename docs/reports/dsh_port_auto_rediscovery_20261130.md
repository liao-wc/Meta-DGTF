# DSH 端口漂移自愈（Round 94，2026-11-30）

## 根因
```text
DSH GUI 端口从 63262 漂移到 49597；
dsh_web_url.txt 仍指向旧端口；
health 探测失败 → warnings=[dsh_web]。
```

## 修复
```text
1. 持久化 base 端口不通时，health 探测强制重扫；
2. 扫描阶段 RPC 判据 1.2s 易误判，http 候选做 8s 长超时复验；
3. 复验成功自动写回 dsh_web_url.txt。
```

## 实测
```text
故意把文件改回 63262：
  PROBE state=ok
  base=http://127.0.0.1:49597
  FILE_AFTER=http://127.0.0.1:49597

App 2.16.159：
  warnings=[]
  dsh.state=rpc_busy
  dsh.base=http://127.0.0.1:49597
```

## 门禁
```text
FastGate：42 / 42 PASS
quick：6/6 ok
```