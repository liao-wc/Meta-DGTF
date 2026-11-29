# App SA 链路：窗口生命周期（Round 108，2026-11-30）

## 实测
```text
打开记事本：249ms，已执行 app_launch
最小化窗口 mcp_uia_accept_003253.txt - Notepad：528ms，done
还原窗口 同一标题：463ms，done
标题不匹配：window_not_found，23ms/13ms 快速失败
关闭窗口：仍返回审批提示（destructive），不绕过

测试记事本已关闭（verified=true），临时文件已清理。
```

## 修复
```text
SA unified 入口增加窗口生命周期非破坏性快路径：
  最小化/还原/恢复/激活/显示/最大化
  进程内 desktop_window，标题精确匹配。

删除动作仍走审批，不因为快路径绕过安全门。
```

## 当前
```text
App：2.16.173
warnings：[]
时间：08:00
普通模式：未改动
```