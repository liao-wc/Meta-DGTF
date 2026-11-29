# 执行后自动清理（Round 88，2026-11-29）

## 原则
```text
执行完成后关闭自己打开的临时标签/窗口/进程，删除临时文件；
用户已有资源不动。
```

## scripts/sa_cleanup.py
```text
只清理测试资源：
  1. 浏览器 tab：仅 example.com / Example Domain
  2. Notepad：标题含 mcp_uia_accept / mcp_chain_script
  3. tmp 测试文件：UIA/chain/hybrid/context/closed_loop
  4. >30min 的 msedgedriver / chromedriver

不关闭：
  用户自己的 Edge 窗口/标签；
  非测试命名的 Notepad；
  其它用户进程。
```

## 实测
```text
手动清理：移除 9 个测试临时文件，0 测试 tab，0 测试 Notepad；
用户 Edge 窗口保留。

套件末尾自动执行：
  cleanup ok=true
  removed_files=4
  closed_tabs=0，closed_notepad=0
```

## 套件
```text
mcp_acceptance_suite 末尾新增 cleanup 项；
quick 每次都执行收尾清理。
```