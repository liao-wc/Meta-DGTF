# App V2.15.4（2026-11-18）

## 无头命令窗口
- 新增 dgtf_super_agent/src/headless.py：SA 包导入即给子进程加 CREATE_NO_WINDOW。
- App 进程原有 Popen 无窗口守卫保留；pythonw + 无窗口双层兜底。
- detached worker 保持 DETACHED_PROCESS，不弹控制台。

## 人类协作 App 接入
- /api/autonomy/human 待答问题
- /api/autonomy/approvals 待批审批
- /api/autonomy/outbox 外部投递回执
- 自主面板新增「待答 / 待批 / 外部投递」按钮
- 状态栏显示待答/待批数量

## 修复
- CHANGELOG 顶部补回引擎版本标记，fast_gate snapshot_numbers 恢复。
- 恢复被误覆盖的 safety/loop（六项 gap 代码），回归脚本 8/8 PASS。

## 验证
- SA 单测 322/322 PASS（skipped=1）
- 六项 gap 聚合门禁 8/8 PASS
- App 自测 495/0
