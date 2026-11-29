# Meta-DGTF App V2.16.151

## 新增

- `/api/sa/activity`：SA 现场可见性快照。
- `/api/health.activity`：前台窗口/进程、可见窗口、最近工具事件。
- Super Agent 概览新增：
  - `SA 现场可见：前台 <title> · <process>`
  - `可见窗口：A | B | C`
  - `最近工具：tool:ok · ...`

## 目的

SA 迭代过程中打开的浏览器、窗口、UIA/工具不能被“藏起来”；
用户在同一页能看到前台是谁、可见窗口有哪些、最近执行了什么。

## 兼容
```text
新增字段与三行 UI，不改既有字段语义。
```