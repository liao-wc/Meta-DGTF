# Meta-DGTF App V2.16.190

## 新增（测试辅助）

- `?sa_uitest=1`：只切 Super Agent 模式并把标题标记为 SA_UITEST_READY，
  不自动提交，用于真实 UI 自动化时安全识别/关闭测试页。
- `scripts/app_ui_real_send_acceptance.py`：真实输入+Enter 验收脚本，
  带 title-gated 清理；当前主输入受 SA 首页层/键盘 provider 限制，保留诊断。

## 说明
```text
普通模式未动；自动验收仍用 ?sa_autotest=1。
```