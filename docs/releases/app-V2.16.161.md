# Meta-DGTF App V2.16.161

## 修复

- `dsh_web` 在探测锁竞争时 state=busy，被误报 Web 不可达；
- busy 表示“另一个探测正在进行”，不代表 DSH Web 不可达；
- dsh_web 判定接受 ok / rpc_busy / busy。

## 实测
```text
App 启动后 health 首包不再带 dsh_web；
后续真实探测会收敛到 ok 或 rpc_busy。
```