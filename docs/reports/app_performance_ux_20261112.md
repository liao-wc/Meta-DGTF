# App 性能与 UX 实机验收

时间：2026-11-12 19:25 CST

## 优化

- 前端请求超时：DSH 实时读取从 90s 降到 15s；
- Super Agent 轮询在页面隐藏时暂停；
- 轮询增加 busy 保护，避免请求重叠；
- 页面恢复可见时立即刷新；
- 子会话状态缓存，降低后端 DSH 压力。

## 实机验收

脚本：`python scripts/app_performance_ux_check.py`

    ok: true
    页面加载：244.7ms
    DOMContentLoaded：234.2ms
    /api/health：7ms
    /api/agent/closed_loop/state：376ms
    /api/dsh/current/events：307ms
    打开配置面板：1675ms
    架构流水线：治理/派发/收集/统一/学习/恢复
    角色：引擎/治理/App/DSH/学习
    关闭面板：panel-open=false，输入框存在
    首屏恢复：true

## 门禁

orchestration tests：3/3 PASS
app_version_check：PASS
app_full_check：PASS
file_integrity_check：bad=0