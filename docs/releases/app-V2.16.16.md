# App V2.16.16（2026-11-23）

## 远程控制会话
- POST /api/desktop/remote/session：创建 900s 一次性 control token。
- GET /api/desktop/remote/status / screenshot。
- POST /api/desktop/remote/input：move/click/scroll/type/hotkey，最多 80 动作。
- POST /api/desktop/remote/close：关闭并失效 token。
- 所有远程输入写 action_audit。

## 实测
- 创建 session，截图 1920x1080。
- 远程点击输入框 → 输入 REMOTE APP INPUT → 点击按钮。
- 程序输出 clicked:REMOTE APP INPUT。
- 关闭后 token 立即失效。

## 安全边界
- App 默认仍只监听 127.0.0.1；真远程需用户自建隧道/端口转发。
- 远程客户端需要 App access token + control token 两层。
- token TTL 900s；可随时 close 全部会话。