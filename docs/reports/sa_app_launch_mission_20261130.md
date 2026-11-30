# app_launch Mission 验收（2026-11-30）

## 新增
```text
受控动作 app_launch（workspace-write + allow_write）：
  目标“打开/启动 记事本/计算器/画图/资源管理器”自动生成；
  通过 sa-desktop app_launch 真实启动。
```

## 实测
```text
goal=打开记事本
permission=workspace-write，allow_write=true

结果：
  status=done
  step=1
  actions=[{"op":"app_launch","app":"记事本"}]
  last_output=已启动应用：记事本 / 已启动：notepad
  进程 Notepad PID 7144 已启动
  测试后已 taskkill 清理
```

## 测试
```text
executor 权限测试：待跑
```