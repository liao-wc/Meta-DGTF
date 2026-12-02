# 成熟项目能力：#1–#5 进展

## #1 全栈模板 ✅

- React + Python API + SQLite + 集成测试 + 一体化 E2E；
- 真实交付 deliver-fullstack-demo3/obs PASS。

## #2 部署目标 ✅（适配器级）

- local / webhook / generic_webhook；
- 递归 dist assets、zip 上传、Bearer token env、显式门；
- 本地 webhook 接收 49,295 bytes，HTTP 200；
- 真实云厂商凭据未配置，未做真实云发布。

## #3 生产观测/安全 ✅

- 生成后端自动加 /health、/metrics、安全头、结构化日志；
- 可观测性 pytest；
- deliver-fullstack-obs 真实 PASS。

## #4 任务规划与状态 ✅

- docs/EXECUTION_PLAN.md；
- docs/TASK_STATE.json：任务 attempts/status/files/rounds/evidence；
- 交付完成后 round 结果落盘；
- deliver-strict-demo 验证状态文件。

## #5 人类门最小化 ✅（低风险）

- docs/STANDING_APPROVALS.json；
- local_deploy=true 时可 standing approval 执行本地部署；
- 外部发布/不可逆动作仍显式门；
- 验证 gate: standing_approval:local_deploy。

## 待深化

- 真实云目标需用户提供 provider/url/token；
- 复杂任务多轮重规划目前为状态记录 + 质量修复轮，不是完整 planner。