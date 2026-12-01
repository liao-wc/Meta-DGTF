# 第8轮：SA 对话系统 remote 直连与任务闭环

## 改动

1. 新增 chat_orchestrator：
   - 纯对话识别（无工具/写意图）。
   - remote 主 worker + 本地备份 worker 并行。
   - remote 成功立即返回，不等待本地 worker 退出。
   - remote 失败才用本地结果；都失败回退 DSH。
2. App worker 接入直连：
   - 纯对话直接返回，记录 executor=sa_direct/backend/workers。
   - 工具/写任务继续走 DSH（唯一能真实执行工具的路径）。
3. UI：
   - 标题显示「SA 对话直连 · remote」，不再误标 DSH。
   - 步骤展示 backend / workers。
4. DSH 任务可靠性：
   - session/prompt 改 priority + 60s，忙时退避重试3次。
   - bind 失败不再用空 session；统一解析：复用绑定→priority 创建→主会话回退→明确报错。

## 真实证据

- 纯对话 E2E：
  executor=sa_direct，backend=remote，remote worker 497ms；
  回答：我是 Meta-DGTF 的 Super Agent…
- 工具任务 E2E：
  「读取 README.md 第一行标题」→ executor=dsh，61s 完成，
  结果：Meta-DGTF-道生三阶模型（正确）。
- SA 全套：897 passed / 1 skipped / 0 failed。
- fast_gate：42/42 PASS。
- App 2.16.307，health warnings=[]。

## 说明

- 全量 acceptance 单次约20分钟（V2 79文件+60步），本轮不再重复；
  旧 acceptance 证据 PASS 53 / SKIP 7 / FAIL 0 仍在有效期内。
- 下一轮：补多 worker 竞速投票、答非所问质量门、任务失败自动重试与结果校验。