# Meta-DGTF App V2.16.150

## 新增

- Super Agent 概览“操作预检”行增加后台执行比例：
  `后台 X%` 来自 `playbook.background_rate`。

## 背景

执行策略已改为后台优先（UIA/CMD/PowerShell/Office/context 等），
把比例放到概览，能直接看出是否在退化为截屏/前台路径。

## 兼容
```text
只增 UI 文本，不改接口字段。
```