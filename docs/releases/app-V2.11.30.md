# App 2.11.30

日期：2026-11-12
主题：本地 Super Agent 统一输出、子会话重试与 App 多次实机验收

## 改动

- 四者闭环队列默认向子1/子2/子3 派发任务；
- 子会话执行后固定恢复主会话；
- 子会话超时自动取消并简化重试一次；
- DSH 回合错误写入 turn_errors.jsonl；
- 多子会话结果由本地 Super Agent 统一输出；
- App 新增 Super Agent 统一输出实时面板（1.5s 轮询）；
- 完成多次 App 实机验收：live_app_acceptance、browser_e2e_check、ui_automation_check、自定义交互。

## 验证

- app_full_check：PASS
- app_version_check：PASS
- file_integrity_check：bad=0
- 四者闭环：子1/子2/子3 统一输出 "重试完成"

## 边界

子会话仍顺序执行；真实 invalid JSON 回合错误尚未在线上复现；未 push。