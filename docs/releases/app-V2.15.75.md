# App V2.15.75（2026-11-20）

## 全局性能优化 Round 4（提案列表投影 + 验收工具安全）
- /api/dsh/proposals 默认投影：去掉 self_reviews / triage_history / events /
  reassessments（仅留最近一条）/ 知识元数据 / triage.project 等列表用不到的字段；
  响应体 **1123.6KB → 538.1KB（-52%）**。完整记录仍可通过
  /api/dsh/proposals/<id> 或 ?full=1 获取，列表 UI 所需字段全部保留。
- 修复验收工具会覆盖并发编辑的问题：_mk_guard_fix_selftest.py 原来整文件
  备份/回写 server.py，会把验收期间其它 Agent 的未提交修改一并回滚；
  _mk_fresh_selftest.py 同样整文件回写 file_integrity 记录。现在改为
  「只回滚本测试改动的锚点/仅在记录仍是本测试内容时恢复」。
  实测：打补丁后运行 guard_fix_selftest，并发源码标记与提案投影均保留。

## 验证
- 全量验收（--skip-service）：**PASS 40 / SKIP 9 / FAIL 0**（49 步，13:56 完成）。
- guard_fix_selftest 自测：损坏判红/恢复判绿 PASS，且并发编辑保留。
- 提案列表投影：核心字段（id/status/task/plan/triage）保留，triage 摘要键齐全。
