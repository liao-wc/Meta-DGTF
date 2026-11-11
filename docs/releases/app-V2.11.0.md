# App V2.11.0（2026-11-11，MINOR · 侧边栏收口与自改进记忆）

## 改动

- 侧边栏头/底栏 42px 白色，宽度 324px，状态信息蓝色并隐藏数值。
- 三处区域透明、按钮白色、蓝框黑字。
- 自改进建议持久化并在 self_check/架构页显示条数。
- mission worker 按 slot 单实例，修复并发误失败。

## 验证

- 侧边栏尺寸/颜色：PASS
- 状态数值隐藏：PASS
- 三处区域 UI：PASS
- 自改进记忆计数：PASS
- worker 单实例：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
