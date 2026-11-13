# App V2.11.182 发布说明

日期：2026-11-14
主题：异步任务陈旧恢复

## 改动

新增 dgtf_app/async_runs.py：

- 扫描 async_runs/*.json；
- status 为 queued/running 且文件超过 300s：
  - 标记 timeout；
  - error=stale_async_run；
  - final 提示可重新提交；
- 原子写回。

接入：

- watchdog 每 60s 扫描；
- App 启动时强制扫描一次；
- 恢复动作写入 watchdog actions。

## 验证

async_recovery 验收：

async_recovery.scanned          PASS
async_recovery.stale_timeout    PASS
async_recovery.fresh_untouched  PASS
async_recovery.done_untouched   PASS
async_recovery.count            PASS

门禁新增 async_recovery，扩为 29 套。

版本号 2.11.181 → 2.11.182，缓存标记 2.11.182-async-recovery。
