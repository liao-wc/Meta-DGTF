# App V2.11.200 发布说明

日期：2026-11-14
主题：全命令无头

## 改动

1. browser_e2e_check.py
   - 强制 --headless=new；
   - --visible 仅兼容参数，不再显示浏览器。

2. live_browser_server.py
   - 增加 --headless=new。

3. visible_app_live.py
   - 增加 --headless=new。

4. 保持：
   - Selenium 统一无头；
   - App 子进程统一 CREATE_NO_WINDOW。

## 验证

- 三个脚本 py_compile rc=0；
- browser_e2e_check 已确认 headless=True；
- super_agent_browser_check 无头两轮此前全 PASS。

## 说明

不再提供可见浏览器模式，避免任何命令弹窗。

版本号 2.11.199 → 2.11.200，缓存标记 2.11.200-headless。
