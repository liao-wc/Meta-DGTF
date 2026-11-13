# App V2.11.166 发布说明

日期：2026-11-14
主题：高负载健康接口快速化与实机 UI 验收记录

## 改动

- /api/super_agent/health 默认轻量快路径：
  - 不读 control 文件、不查 DSH；
  - 直接返回 worker_slots / limits / 空 latest；
  - ?full=1 保留完整健康读数；
- coordinator / session_permissions 后台缓存；
- unified/status 的异步 warming 缓存经实机验证会让首屏一直等待，已回退为同步；
- 浏览器验收增加 DGTF_UI_ONE_TURN=1 单轮模式，便于高负载下做 UI 冒烟。

## 实机 UI 验收

已通过：

page.loaded = PASS
draft.restored = PASS
click.super_agent_no_switch = PASS

一次运行：

turn1.output = PASS
detail = “你好 / 03:44 / 你好！我在，有什么可以帮你的吗？”

## 未通过项

高负载下统一运行接口：

/api/super_agent/unified/run
实测 59.28s

浏览器 120s 等待仍会超时；整轮 UI 验收未通过。

结论：前端视图本身可用，瓶颈在 App 同步执行 run 的后端路径，需要异步提交化。

版本号 2.11.165 → 2.11.166，缓存标记 2.11.166-health-fast。
