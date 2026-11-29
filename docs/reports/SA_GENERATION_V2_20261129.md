# SA 工程代际 V2（2026-11-29）

## 代际账本
```text
dgtf_memory/evolution/generation.json：
  generation：2
  previous_generation：1
  能力清单：dgtf_memory/evolution/capabilities.json

apply 只有在门禁全通过时才升代；
失败自动回滚 previous generation。
```

## 第 2 代能力（相比第 1 代）
```text
1. 原生 UI Automation：控件树/读文本/写文本/点击/回读验证
2. cmd / PowerShell / desktop_run 统一终端工具
3. Office COM：Excel/Word 直接写读
4. 录屏：clip/start/stop/status；MKV/TS；区域录制
5. 窗口生命周期：打开/关闭/最小化/最大化/还原/激活
6. 情境感知：前台窗口/进程/pid/光标/可见窗口/剪贴板/自主状态
7. 双向监督：Agent 与后端 HMAC 签名回执，篡改可发现
8. 操作手册 + 执行前强制预检 + 闭环回读验证
9. 后台优先策略（当前后台率 88%）
10. 云端臂 + 402/429 退避 + 云端答案回退
11. 复合任务拆步执行（然后/接着/随后）
12. 进化引擎：能力盘点 → 代际快照 → 门禁 → 升代/回滚
```

## 盘点
```text
desktop tools：23
playbook tools：34
missing_playbook：[]
capability groups：11（app/browser/com/file/input/mcp/process/shell/uia/vision/window）
```

## 代际门禁
```text
action_governor tests：通过
playbook coverage tests：通过
tool_playbook_check：通过
mutual_watch tests：通过
```

## 边界
```text
这是工程代际账本，不是科学意义上的“自我意识”证明；
每次升代都要求真实门禁通过，失败回滚。
```