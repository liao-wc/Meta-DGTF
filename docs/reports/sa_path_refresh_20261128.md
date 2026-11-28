# SA 安装后 PATH 刷新（2026-11-28）

## 问题

winget 安装器更新注册表 PATH，但当前 App 进程已有环境变量不会自动刷新：

```text
winget 安装 bat 成功
→ bat --version 在当前进程找不到
```

## 修复

`action_governor._refresh_env_path()`：

```text
读取 HKCU\Environment Path
读取 HKLM\...\Session Manager\Environment Path
展开变量、去重
合并写回 os.environ["PATH"]
```

触发点：

```text
shell 执行前
write_run 执行前
```

## 端到端验证

自主目标：

```text
运行命令：bat --version
```

结果：

```text
status：done
attempts：1
answer：bat 0.26.1 (979ba22)
```

不再需要绝对路径。

## 回归

```text
windows PATH refresh  PASS
BACKEND RESILIENCE PASS 46 / 0
```
