# App SA 链路：MCP 接管与文件写入（Round 104，2026-11-30）

## 修复
```text
1. self_kernel 排除动作任务（写入/读取/执行/打开等），
   不再把“写入文件”抢答成知识讲解。

2. SA unified 对 `调用 MCP 工具 sa-desktop.*` 走进程内 DISPATCH：
   共享同一套桌面工具实现，不重复起外部 MCP 子进程。
```

## 实测
```text
调用 MCP 工具 sa-desktop.desktop_context，参数 {}：
  1442ms，kind=app_action，status=done
  前台=app后端设计 — DeepSeek Harness，窗口6个
  verified=true

写入文件 tmp/app_sa_write.txt，内容 APP_SA_WRITE_OK：
  1933ms，kind=dispatch，status=done
  “已写入并回读验证”，evidence verified=true
  文件真实存在，内容 APP_SA_WRITE_OK
```

## 对比
```text
sa-desktop MCP 调用：14s → 1.44s
文件写入：此前被 self_kernel 抢答 → 现在真实写入并回读验证
```

## 边界
```text
只改 SA 专属 unified 入口与 self_kernel；
普通模式未改动。
```

## 当前
```text
App：2.16.169
warnings：[]
时间：07:45
```