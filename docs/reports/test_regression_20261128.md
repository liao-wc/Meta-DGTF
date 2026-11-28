# 真实测试集回归与修复（2026-11-28 · 最新）

## 结果

```text
748 passed, 1 skipped, 32 subtests passed
```

## 近期修复

- 多命令动作保留分号后命令，同时仍剥离自然语言“并返回/然后”子句。
- DNT layer_runtime fail-closed、传参修正、测试目标豁免。
- 桌面 focus 验证、剪贴板输入。
- 安装后 PATH 刷新。

## 复验

```text
pytest dgtf_super_agent/tests -q
→ 748 passed / 1 skipped
```