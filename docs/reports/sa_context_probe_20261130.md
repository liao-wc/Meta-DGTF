# context_probe Mission 验收（2026-11-30）

## 新增
```text
只读动作 context_probe：
  前台窗口/进程；
  光标坐标；
  剪贴板头部；
  自主状态；
  加入 READ_ONLY_OPS。
```

## 实测
```text
goal=查看当前前台窗口和剪贴板
max_steps=1，read-only

结果：
  status=done，step=1
  actions=[{"op":"context_probe"}]
  last_output：
    前台窗口：Meta-DGTF · 个人工作台 …（msedge.exe）
    光标：(419,118)
    剪贴板头部：
    自主状态：idle
```

## 修复
```text
旧窗口正则把“查看当前前台窗口”也当 window_list；
已收紧为只匹配“可见窗口/窗口标题/窗口列表”。
```