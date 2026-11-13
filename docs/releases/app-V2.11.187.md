# App V2.11.187 发布说明

日期：2026-11-14
主题：审计临时目录清理（提案 1 执行）

## 背景

人工确认提案：

清理 _audit_tmp 约 122MB 临时审计文件。

实际检查：

_audit_tmp 已增长到约 509MB / 6331 文件。

## 工具

新增：

scripts/cleanup_audit_tmp.py

- 默认 dry-run；
- --days N 选择年龄；
- --apply 先归档 zip 并 testzip 校验，再删除；
- 归档写入：

  dgtf_memory/audit_archives/

## 执行结果

7 天以上：

4090 文件 / 93.8MB
→ audit_tmp_20261114_075403.zip 23.2MB

1 天以上：

6206 文件 / 501.5MB
→ audit_tmp_20261114_075503.zip 254.8MB

清理后：

_audit_tmp = 7.2MB / 125 个近期文件

两个归档 testzip 均通过，可追溯。

## 结论

提案 1 的低风险清理已完成；归档策略保留，等待用户确认是否需要进一步缩短保留期。

版本号 2.11.186 → 2.11.187，缓存标记 2.11.187-audit-cleanup。
