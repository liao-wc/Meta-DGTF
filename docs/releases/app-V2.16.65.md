# App V2.16.65（2026-11-24）

## UIA 控件树 + Invoke
- 新增 uia_ops.py：GetRootControl / WindowControl / ButtonControl / GetInvokePattern。
- 实测：找到 SA UIA TEST 窗口，读取 7 个控件节点，定位 ButtonControl(UIA INVOKE)，Invoke 后窗口标题变为 SA UIA OK。
- 5 项检查全部通过；新增 GET/POST /api/self/uia；聊天“UIA/控件树/控件 Invoke”；Self 能力 uia_control。