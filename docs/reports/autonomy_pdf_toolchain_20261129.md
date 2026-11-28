# SA 自主安装并使用 PDF 工具链（2026-11-29）

## 链路

```text
1. 安装PDF工具链：done，attempts 1
2. 生成PDF报告：done，attempts 1
3. 回读PDF文本：done，attempts 1

tmp/sa_toolchain.pdf = 1356 bytes
pypdf 回读文本包含 SA_TOOLCHAIN_OK
```

## 使用的新工具

```text
reportlab：生成 PDF
pypdf：解析 PDF 文本
两者由 SA 通过 pip --user 自主安装
```

## 意义

```text
SA 已能从零安装文档工具链、生成真实文档、
再用另一套库回读验证内容；
这是“安装软件/依赖并实际使用”的完整闭环。
```