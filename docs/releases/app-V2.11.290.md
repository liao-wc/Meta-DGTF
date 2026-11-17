# App V2.11.290 发布说明

日期：2026-11-17
主题：async 超时 90s→300s，复杂任务不再误杀

## 问题

- async 执行硬超时 join(90)，多文件重构/全仓分析等复杂任务被误判 timeout；
- 用户看不到最终结果。

## 修改

- async 执行超时放宽到 300s；
- 支持 payload.async_timeout_s 覆盖；
- 超时提示文案带实际秒数；
- 更新 CHANGELOG 与发布说明。

## 验证

- 实机：检查 dgtf_super_agent/src 下所有 .py 语法，remote 28.1s 完成；
- 递归 73 个文件，ast.parse + compileall 双路交叉验证，0 错误；
- 后端 23/23、三套 SA 判据 PASS、门禁 32/0。

版本号 2.11.289 → 2.11.290。
