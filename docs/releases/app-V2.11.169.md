# App V2.11.169 发布说明

日期：2026-11-14
主题：异步运行独立状态与 APP 实机 UI 验收通过

## 改动

- 异步 run 独立状态文件：

  dgtf_memory/agent_console/async_runs/<run_id>.json

- 状态接口按 run_id 优先读取该文件：
  - 不再受共享 latest 频繁切换影响；
  - 不再被 control 文件锁拖住；
- 后台执行增加 90s 超时：
  - 超时写 status=timeout + 可重试提示；
  - 避免 UI 无限等待。

## APP 实机 UI 验收

浏览器 Selenium：

page.loaded                   PASS
draft.restored                PASS
click.super_agent_no_switch   PASS
turn1.output                  PASS
header.visible                PASS
content.no_runtime_group      PASS
screenshot.saved              PASS（69838B）

实测：

提交 2.66s
最终状态 done
最终回复：你好！我在，有什么可以帮你的吗？
截图：outputs/super_agent_browser_check.png

## 版本

2.11.168 → 2.11.169
缓存标记：2.11.169-async-isolated
