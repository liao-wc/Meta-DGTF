# App V2.16.26（2026-11-23）

## 还原配置页遮罩透明度
- 用户要求：配置页/自我模型页背景透明度保持原样，不允许改成不透明。
- 恢复为 body.sa-config-open #sheet { background:rgba(3,6,16,.40) !important; }。
- 自我模型正文/消息区仍保持透明背景，与页面一致。

## 自检固化
- 新增 scripts/ui_theme_invariants.py：检查所有 sa-config-open #sheet 规则背景只能是 rgba(3,6,16,.40)。
- 写入 fast_gate 检查项 ui_theme_invariants。
- 负向测试：把 .40 改成 #040812 时自检必须 FAIL。