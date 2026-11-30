# App UI 真实发送端到端验收（2026-11-30）

## 路径
```text
共享 browser MCP：
  sa_browser_goto App URL
  sa_browser_click_text("Super Agent")
  sa_browser_page_click textarea(5)
  sa_browser_page_type("用一句话说明当前本机 SA 在线状态")
  sa_browser_click_text("开始深究")
  sa_browser_page 复读 + 关闭标签页
```

## 结果
```text
点击前：Super Agent placeholder
输入文本：用一句话说明当前本机 SA 在线状态
点击“开始深究”：ok=true

12 秒后页面出现：
  复制 / 跟随最新消息
  产物 / 运行日志 / json
  载入历史会话
  → 说明任务已完成并渲染结果

App 会话查询：
  sid=auto-mx05j16l
  title=用一句话说明当前本机 SA 在线状态
  status=done
  run_id=sa-79e5ce8905
  preview=SA 在线状态：在线。
    autonomy daemon 心跳 21.4 秒前（ticks=865），
    guard 心跳 2.7 秒前（ticks=1496）。
```

## 第二次 UI 发送：窗口任务

```text
App UI：
  Super Agent 模式
  输入：列出当前可见窗口标题
  点击“开始深究”

页面变化：
  出现 复制 / 跟随最新消息 / 产物 / 运行日志 / json
  → 任务已执行并回显

App 会话：
  sid=auto-mx05j16l
  n=4（同一会话记录多轮）

服务端活动：
  /api/sa/activity recent_tools：
  playbook_preflight window_list ok=true
  ts=1796005554（10:25:54）
```

结论：浏览器操作 App UI 不仅能做自我问答，
也能触发真实桌面工具（window_list）执行。
## 结论
```text
真实用户路径闭环：
  浏览器操作 App UI → 输入问题 → 点击发送 → SA 调度执行 → 结果回显 → 会话落库。
无云端费用（backend=sa_core）。
```

## 当前
```text
App：2.16.175
warnings：[]
```