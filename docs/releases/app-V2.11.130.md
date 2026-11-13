# App V2.11.130 发布说明

日期：2026-11-13
主题：主会话消息直接插话

## 改动

- 主会话消息新增 mode=now：
  - 无论当前是否在跑，先走 steer 直接插话；
  - steer 在空闲被 DSH 拒绝时，内部回退 queue 立即开始，不等待；
  - 失效 2s 会话状态缓存，避免刚开轮次误判空闲；
  - 返回 effective_mode 与 steer_fallback。
- 前端主会话提交改为 now：
  - submitDshCurrentTask
  - saDshSubmit
- 不再显示“排队执行”，改为“已立即提交”。
- 更新 main_no_queue 验收：
  delivery=now
  requested_mode=now
  effective_mode=steer

## 验证

main_no_queue：

delivery = now
requested_mode = now
effective_mode = steer
text 不含“排队”

版本号 2.11.129 → 2.11.130，缓存标记 2.11.130-main-now-steer。
