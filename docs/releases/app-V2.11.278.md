# App V2.11.278 发布说明

日期：2026-11-16
主题：WorkBuddy 一键登录 + 启动自动识别授权态

## 一键入口

项目根目录新增 `login_workbuddy.cmd`，双击即可：

1. 自动探测 node.exe（`DGTF_NODE_EXE` 可覆盖）
2. 自动探测 codebuddy CLI（`DGTF_CODEBUDDY_EXE` 可覆盖）
3. 进入 TUI 后输入 `/login`，按提示完成账号授权
4. 完成后输入 `/exit`

脚本内容全 ASCII，避免 cmd.exe 编码问题。实测路径解析：

```
Node : C:\Users\18432\.workbuddy\binaries\node\versions\22.22.2-6\node.exe
CLI  : E:\workbuddy\resources\app.asar.unpacked\cli\bin\codebuddy
```

## "启动 App 自动授权"的准确含义

CLI 登录是**人工账号认证**，程序无法代替您完成授权。这里实现的是自动识别：

- App 启动 3 秒后，后台线程跑一次最小调用探测登录态（约 12s，不阻塞启动）
- 结果缓存 5 分钟，`plan()` 只读缓存，不会在调度时同步等待
- **已登录**：两个 WorkBuddy 后端自动进入调度候选
- **未登录**：两后端自动退出候选并给出原因，不再被选中后浪费 120s 超时

新增 `GET /api/agent/backends` 返回 10 个后端的可用性、成本档、原因，
以及 `workbuddy_login` 状态。配置面板显示："后端状态：可用 N/10 · WorkBuddy 未登录（…）"。

登录后请重启 App（或等 5 分钟缓存过期）重新探测。

## 判据

- SA 套件 208/208；
- 登录态判据：未登录自动跳过、原因不重复、已登录自动恢复；
- `fast_gate` 32/0。
