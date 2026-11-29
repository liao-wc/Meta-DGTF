# Meta-DGTF App V2.16.173

## 改进（SA 专属链路）

- SA unified 入口增加窗口生命周期非破坏性快路径：
  最小化 / 还原 / 恢复 / 激活 / 显示 / 最大化窗口
  进程内 desktop_window，标题精确匹配。
- 关闭窗口仍走原审批链，**不绕过**破坏性动作确认。

## 实测
```text
最小化窗口 mcp_uia_accept_003253.txt - Notepad：528ms，done
还原窗口 同一标题：463ms，done
关闭测试记事本：直接清理，verified=true

标题不匹配时快速失败 window_not_found（23ms/13ms），不再挂 20–30s。
```

## 说明
```text
只改 SA 专属链路；普通模式未动。
```