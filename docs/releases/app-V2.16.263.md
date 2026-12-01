# Meta-DGTF App V2.16.263

## 取消看门狗无条件启动

- 即使 cancel 时 pid 尚未写入，也启动看门狗。
- 4s 后仍未收尾则强制 cancelled + 归档。
- 修复刚提交任务取消后永远 running、retry 409。
