# App V2.11.168 发布说明

日期：2026-11-14
主题：异步运行可见性加固

## 改动

- 异步线程先落盘 queued run，再执行任务；
- 线程跳过重复 watchdog / bootstrap，避免二次全局锁阻塞；
- 异步异常写入：

  dgtf_memory/super_agent_async_errors.log

- 保留 async=true 快速返回。

## 验证

异步提交：

submit = 2.79s
id = sa-99a771b93b

但共享环境下：

- 同一时间其他代理大量 run 让 latest 频繁切换；
- control 文件/全局锁竞争使 queued 落盘延迟；
- 实机浏览器 turn 输出仍未能稳定完成。

因此 APP 实机 UI 验收本轮仍未整体通过，已作为环境阻塞项记录。

版本号 2.11.167 → 2.11.168，缓存标记 2.11.168-async-visible。
