# 目标第13轮：deepseek_web 真实业务调用

## 实机

- 可见 Edge（非无头）。
- WorkBuddy browser-mcp，browser_id=1。
- 新建 DeepSeek 标签，发送：只回答 WEB_BACKEND_OK。
- 端到端 38136ms，ok=true，answer=WEB_BACKEND_OK。
- meta: tab_id=1, created_tab=true, 思考开。
- 测试标签已 tabs_close 关闭。

## 覆盖

- deepseek_web：真实调用通过。
- 用户标签页：未占用/未残留测试标签。
- 目标保持 active；WorkBuddy 业务调用待测。