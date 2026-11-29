# DSH 端口稳定性 V2.16.159–161（2026-11-30）

## 问题
```text
DSH GUI 端口漂移（63262 → 49597）；
dsh_web_url.txt 残留旧端口；
App 重启后探旧端口，warnings 长期带 dsh_web。
```

## 修复链
```text
159：base 端口不通 → health 强制重扫；
      扫描 RPC 1.2s 误判 → http 候选 8s 复验。
160：health 缓存命中也持久化 base 到文件。
161：busy（探测锁竞争）不算 Web 不可达；
      dsh_web 接受 ok / rpc_busy / busy。
```

## 实测
```text
把 dsh_web_url.txt 改回 63262：
  deep health → state=ok，base=49597
  文件自动写回 49597

App 2.16.161 启动：
  warnings=[]
  dsh=ok，base=http://127.0.0.1:49597
```

## 门禁
```text
FastGate：42 / 42 PASS
quick：6/6 ok
```