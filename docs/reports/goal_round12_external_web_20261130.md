# 目标第12轮：外部 web 能力探测

- WorkBuddy browser-mcp 可执行。
- browsers_list：Microsoft Edge extension，browser_id=1，capabilities 含 navigation/screenshot/cua/user_tabs。
- WorkBuddy 本地凭证：ok=true（零成本读取，未联网验证）。
- 未打开/占用用户标签页。
- coverage：12/12 effective；conversation/guard/xiaosa 全 true。
- DSH GUI Web RPC：仍 rpc_busy，headless 兜底可用。