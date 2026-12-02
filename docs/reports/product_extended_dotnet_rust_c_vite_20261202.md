# SA 全栈开发扩展：.NET / Rust / C/C++ / Vite + HMR

## 已实现

- .NET SDK 8.0.404（工作区便携）：dotnet new 项目脚手架、build、run；
- Rust 1.100.1（stable-x86_64-pc-windows-gnu + rsproxy）：cargo build/run；
- C/C++：WinLibs gcc/g++ 16.2、mingw32-make，C/C++ 脚手架 + make/run；
- Vite + React 脚手架；
- pnpm install/build（npmmirror registry）；
- dev server 启动/停止管理；
- HMR 浏览器验收：修改 App.jsx v1→v2，Selenium 检测页面更新并截图。

## 真实证据

```text
.NET 8.0.404   dotnet build / run   hello from demo-net
Rust 1.100.1   cargo build / run    hello from demo-rs
C 16.2         make / run           hello from demo-c
C++ 16.2       make / run           hello from demo-cpp
Vite 5.4.21    pnpm install 0      build 1.65s
HMR            v1 → v2  PASS        截图 docs/reports/vite_hmr_*.png
```

## 验证

- pytest：978 passed / 1 skipped / 0 failed；
- dialogue eval：55/55 PASS（dotnet/rust/c/vite/hmr）；
- fast_gate：42/42 PASS；
- App 2.16.380，health=[]。

## 工具链位置

- .NET：dgtf_memory/toolchains/dotnet；
- Rust：dgtf_memory/toolchains/cargo + rustup；
- C/C++：WinGet WinLibs 用户级包；
- manifest：docs/reports/toolchains_manifest_20261202_extended.json。

## 回滚

- 删除 dgtf_memory/toolchains/dotnet、cargo、rustup；
- winget uninstall BrechtSanders.WinLibs.POSIX.UCRT；
- git revert 本提交并发布上一版。