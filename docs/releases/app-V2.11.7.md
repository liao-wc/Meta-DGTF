# App V2.11.7（2026-11-11，PATCH · 主题按钮修复）

## 改动

- 主题菜单移出左上按钮组，挂到页面顶层，z-index 90。
- 抽屉头部新增主题按钮。
- 所有主题按钮统一绑定 .theme-toggle-btn。
- 修复抽屉打开时主题按钮不可用。

## 验证

- 抽屉内主题按钮：PASS
- 菜单显示：PASS
- 菜单层级：90：PASS
- 主题切换生效：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
