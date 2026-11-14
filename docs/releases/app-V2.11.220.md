# App V2.11.220 发布说明

日期：2026-11-14
主题：启动 CPU 热点诊断与修复

## 诊断

临时 faulthandler 每 15s dump 线程栈，定位到：

dashboard._packed_fingerprint 反复 rglob outputs/*.packed.json

启动预热期间持续扫描大目录，抢占 CPU，导致 ping/status 变慢。

## 修复

- _packed_fingerprint 增加 30s 缓存；
- outputs 预热延后 30s；
- timeline 预热 2s → 10s；
- TLS 监听 socket 设置 5s 超时，避免半开握手卡住 accept 主循环；
- 诊断开关仅由 dgtf_memory/faulthandler_on 触发，默认关闭；本次日志已清理。

## 验证

py_compile PASS；线程栈确认启动热点减少。
本地模型加载期 App 仍会变慢，继续治理。

版本号 2.11.219 → 2.11.220，缓存标记 2.11.220-startup-cpu。
