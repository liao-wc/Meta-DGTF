# App V2.15.49（2026-11-19）

## 真实能力验证 + 审计拦截可视化
- App 操作语言覆盖修复：状态页/应用状态/运行状态、配置页/设置、备份页/恢复页。
- 实机 App 操作 3/3 PASS：状态页、备份页+刷新、应用状态读取。
- 真实备份恢复 E2E：临时工作区 create→verify→损坏→错误密码拒绝→restore，2 文件恢复一致。
- 真实写文件审计：模型声称已创建文件，但实际文件不存在；审计 pre.write_evidence 拦截。
- 修复：audit_blocked 不再显示 done；最终输出改为
  「⚠ 审计拦截：...（模型回答未发布）」；normalize 强制 status=error。

## 验证
- real_sa_actions 3/3 PASS
- real_restore_rollback 5/5 PASS
- real_write_audit：文件不存在 + audit_blocked