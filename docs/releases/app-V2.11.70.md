# App V2.11.70 发布说明

日期：2026-11-13
主题：空闲时切换到运行中的对话

## 改动

- 取消“切到空闲会话”的逻辑；
- 首屏空闲 30 秒且无输入时：
  - 查询 /api/super_agent/sessions；
  - 仅当存在 kind=dsh 且 running=true 的运行中对话时，恢复该对话并进入；
  - 没有运行中对话则不切换；
- 不再自动切到空闲会话；
- 版本号 2.11.69 → 2.11.70，缓存标记 2.11.70-running-idle。

## 验证

- python -m py_compile server.py PASS；
- node --check app.js PASS；
- /api/super_agent/sessions 返回运行中的 DSH 会话 id，可用于恢复。
