# App V2.11.151 发布说明

日期：2026-11-14
主题：失败回复可重试与任务号显示

## 改动

- 最终回复元信息增加任务 id：

  完成 · 3 个子会话 · 44.0s · 任务 sa-xxxx

- 非 done 状态（error/timeout/interrupted/canceled）显示：

  重试本次

- 重试直接重新提交原任务；
- 保留复制回复、查看执行过程。

## 验证

浏览器真实验收：

page.loaded = PASS
turn1.output = PASS
header.visible = PASS
turn2.preserved = PASS（turns=2, replies=2）
turn2.no_waiting = PASS
screenshot.saved = PASS（76337B）

版本号 2.11.150 → 2.11.151，缓存标记 2.11.151-retry-meta。
