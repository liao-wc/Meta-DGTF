# SA 自主补覆盖写测试并抓出分类 bug（2026-11-28）

## SA 目标

```text
创建 dgtf_super_agent/tests/test_overwrite.py
运行 pytest
```

## 首轮失败

```text
workspace-write 覆盖已有文件预期 approval_required
实际 stop_reason=ok
→ 分类 bug
```

## 根因

```text
classify 用进程 cwd 判断相对路径是否存在；
实际文件在 ctx.root 下，被误判为“新文件”，
从而绕过审批。
```

## 修复

```text
handle 中按 ctx.root 重新解析 file_write 目标
已存在且非 append → risk=destructive
danger-full-access 工作区内再降级 write
```

## 复验

```text
workspace-write existing → approval_required，文件不变（PASS）
danger-full-access existing → ok，文件更新（PASS）
pytest test_overwrite.py：2 passed
BACKEND RESILIENCE PASS
```