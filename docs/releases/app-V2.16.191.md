# Meta-DGTF App V2.16.191

## 实机 UI 诊断收尾

- 参数 sa_uitest=1 不再预切 SA，由真实点击 Super Agent 决定模式，避免先开后点又把模式切回普通。
- 参数 sa_budget_mode=local_only 供实机 UI 验收指定本地预算。
- scripts/app_ui_real_send_acceptance.py 默认不点击付费确认；只有显式 --confirm-paid 才点确定，防止误触发真实付费运行。

## 实机结论

真实点击发送可触发付费确认弹窗（UI 链路通）；默认取消/不确认，不会启动付费任务；此前一次普通任务已取消，余额读取正常。SA 模式自动验收仍用 sa_autotest=1。
