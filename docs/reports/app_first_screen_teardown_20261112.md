# 实机验收后分步回到首屏

时间：2026-11-12 18:30 CST

## 步骤

1. 关闭任意面板（关闭按钮 + closeSheet 兜底）；
2. 关闭抽屉；
3. 重载当前 App 地址；
4. 等待页面就绪；
5. 验证输入框存在且 body 不含 panel-open。

## 入口

    python scripts/app_first_screen.py

所有实机验收脚本结束时应调用 `live_browser.return_first_screen()`。

## 本次结果

    ok: true
    title: Meta-DGTF · 个人工作台
    body: stage-run
    panel-open: false
    question: true

## 附带改动

- 面板卡片统一 12px 间隔；
- 调度台并入 sa-config 卡片容器；
- 子会话独立输出可点击查看；
- DSH 实时轮询间隔提升到 400ms，事件缓存 0.2s。