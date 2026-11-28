# SA winget 实际安装 bat（2026-11-28）

## 查询

```text
winget show --id sharkdp.bat
版本：0.26.1
发布者：David Peter
许可证：Apache-2.0
```

## 自主安装

目标：

```text
运行命令：winget install --id sharkdp.bat -e --source winget
          --accept-package-agreements --accept-source-agreements --silent
```

结果：

```text
status：done
attempts：1
已找到 bat 0.26.1
正在下载 ...bat-v0.26.1-x86_64-pc-windows-msvc.zip
已成功验证安装程序哈希
已成功提取存档
已修改路径环境变量；重启 shell 以使用新值
添加了命令行别名："bat"
已成功安装
```

## 自主运行验证

安装器未刷新当前 App 进程 PATH，因此用包内绝对路径：

```text
目标：运行命令：& C:\Users\...\bat-v0.26.1...\bat.exe --version
status：done
attempts：1
answer：bat 0.26.1 (979ba22)
```

## 结论

SA 已实机完成：

```text
winget 查询 → 下载 → 哈希校验 → 解压安装 → 绝对路径运行验证
```
