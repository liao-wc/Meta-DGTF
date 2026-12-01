# Meta-DGTF App V2.16.365

## DSH busy 退避增强

- 按 circuit open 剩余秒数动态等待，最多5次。
- 避免 4.2s circuit 刚好耗尽重试导致“DSH 执行失败”。
