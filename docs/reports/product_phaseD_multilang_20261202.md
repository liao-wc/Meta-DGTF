# SA 全栈产品开发能力 · Phase D：多语言工具链

## 已实现

- 工作区便携工具链安装器：
  - 下载/解压到 dgtf_memory/toolchains/；
  - manifest + sha256；删除目录即回滚；
  - 支持 Go、Java；
- Go：脚手架、go build/test/run；
- Java：脚手架、javac、java -cp 运行；
- 现有 Node/Python 工程命令保持。

## 真实证据

```text
Go 1.27.4 安装 45s
  go test ./...   ok demo-go 2.139s
  go build        ok
  go run .        hello from demo-go
Java 21.0.13.1 安装 147s
  javac src/Main.java ok
  java -cp src Main   hello from demo-java
```

manifest：docs/reports/toolchains_manifest_20261202.json

## 验证

- chat 单测：71 passed；
- dialogue eval：46/46 PASS（go_version/java_version/go_project）；
- fast_gate：42/42 PASS；
- App 2.16.378，health=[]。

## 边界

- 暂只支持 Go/Java 便携安装；
- .NET SDK、Rust、C/C++ 编译器仍未安装；
- 工具链存储在 dgtf_memory/toolchains，可整体删除回滚。