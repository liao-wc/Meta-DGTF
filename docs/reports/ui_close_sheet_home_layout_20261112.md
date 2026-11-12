# 关闭面板后首屏布局恢复

时间：2026-11-12 18:55 CST

## 问题

`closeSheet()` 只移除了 `panel-open`，没有清理：

- `body.sa-config-open`
- `#sheet .sheet-page.active`

导致关闭配置面板后，首屏仍按配置态排版，欢迎语/输入框看起来异常。

## 修复

- `closeSheet()` 同时移除 `sa-config-open`；
- 清除 `#sheet .sheet-page.active`；
- 保留 welcome/composer 正常首屏布局。

## 实测

    打开：body=stage-empty sa-config-open panel-open
    关闭：body=stage-empty，active=false
           welcome=flex，runlog=none
    新会话：body=stage-empty，composer.top=294

## 同时完成

- Super Agent 配置面板支持输入任务并「派发」；
- 派发任务自动进入子1/子2/子3 并行队列；
- 最近任务与统一输出实时刷新。