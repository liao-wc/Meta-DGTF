# App V2.11.155 发布说明

日期：2026-11-14
主题：团队子会话来源进入统一视图

## 改动

- 团队成功行保存 sources：
  - session_name；
  - session_id；
- /api/super_agent/unified/status 团队分支返回：
  - sources；
  - children_done；
- 统一视图最终回复可显示真实“汇总来源/子会话数”。

## 验证

- py_compile PASS；
- App health PASS；
- 团队任务本次因 DSH 子会话超时降级 team_local，未产生真实 sources，
  因此来源字段待下次真实成功团队任务最终确认；
- 浏览器视图验收仍 PASS。

版本号 2.11.154 → 2.11.155，缓存标记 2.11.155-team-sources。
