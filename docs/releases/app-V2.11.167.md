# App V2.11.167 发布说明

日期：2026-11-14
主题：统一运行异步提交

## 问题

/api/super_agent/unified/run 同步执行完整任务：

实测 59.28s

浏览器等待 120s 仍会超时，UI 首屏被阻塞。

## 修复

- unified/run 支持 async=true：
  - 立即返回 queued + run_id；
  - 后台线程执行任务；
- 前端 startUnifiedSaHome：
  - 提交带 async:true；
  - 状态轮询带 run_id，避免被其他并发 run 覆盖。

## 验证

异步提交实测：

async_submit 3.20s
ok=true
async=true
id=sa-4322455c44
status=queued

对比原同步：

59.28s → 3.20s

APP 实机 UI：

page.loaded PASS
draft.restored PASS
click.super_agent_no_switch PASS

高负载下整轮 turn 输出仍超时，未虚报通过；下一轮继续做执行侧异步与状态可见性。

版本号 2.11.166 → 2.11.167，缓存标记 2.11.167-async-run。
