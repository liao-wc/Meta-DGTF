# 统一 Super Agent：目标归属与恢复修复

日期：2026-11-12 23:41（Asia/Shanghai）
目标：统一由 Super Agent 调度本地/DSH/App/DGTF 四闭环，异常可自愈并恢复未完成任务。

## 本轮改动

- 目标上下文按会话归属注入：
  - 只有 App 主 DSH 会话收到“检查/恢复目标”指令；
  - 独立执行会话不再收到目标块，避免误建/误恢复目标。
- 恢复接口支持显式 latest 运行记录：
  - POST /api/super_agent/unified/recover 可携带 latest，避免并发 watchdog 覆盖控制文件后恢复错对象。
- 本地恢复改为同步等待任务收尾，写回 final/status 后再返回。
- DSH 健康探测：
  - RPC 最多 3 次重试；
  - 会话 id 最多 2 次重试；
  - 减少 not_dsh 误报。
- 统一自愈：DSH 深探最多 3 次重试。
- 验收矩阵：
  - 恢复用例使用显式 latest，兼容并发覆盖；
  - DSH 健康用例改用 deep=1；
  - 恢复用例不再依赖可能被覆盖的 status 快照。

## 验证结果

Super Agent governor 单测：3/3 PASS
Unified runner 单测：2/2 PASS
验收矩阵 recovery：PASS
最终答案：隔离自愈验收通过
状态：done
recoveries：1

修复前恢复用例失败；修复后在同一隔离矩阵中通过。

## 当前剩余

- 验收矩阵仍未稳定全绿：
  - 受环境中多个 App 8765 实例/并发重启影响，DSH 健康、隔离本地、heal 用例在不同轮次抖动；
  - 需要保证 8765 单实例后再做最终全量验收。
- with-team 尚未跑（会改写生产四闭环快照，需专用时段）。
- 目标仍未收束；当前目标保持 active。

## 证据

- 验收报告：runs/super_agent_acceptance/20261112_233020/report.json
- 修复后恢复通过：runs/super_agent_acceptance/20261112_233844/report.json
- App 版本：2.11.32
