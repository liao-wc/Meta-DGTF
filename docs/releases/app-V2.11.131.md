# App V2.11.131 发布说明

日期：2026-11-13
主题：GUI 会话默认直接插话

## 改动

- 服务端所有当前会话入口未传 mode 时默认 now：
  - /api/dsh/governed
  - /api/dsh/direct
  - /api/dsh/current
  - /api/dsh/sessions/prompt
- now 模式先 steer 插话；空闲被拒时内部回退 queue 立即开始；
- 前端主会话已使用 now；
- GUI 旧客户端/第三方入口即使不传 mode，也不会再排队。

## 验证

main_no_queue：

delivery = now
requested_mode = now
effective_mode = steer

GUI 默认入口：

governed 默认 delivery=now / effective=steer
direct 默认 delivery=now / effective=steer

版本号 2.11.130 → 2.11.131，缓存标记 2.11.131-gui-default-now。
