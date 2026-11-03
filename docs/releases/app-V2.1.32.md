# App V2.1.32 发布说明

发布日期：2026-11-03
上一版：App 2.1.31

## 主题

新增 Ctrl+Alt+A 截图。

## 使用

在 App 页面内按 Ctrl+Alt+A：
- 服务端截取当前全屏；
- 自动保存到 outputs/screenshots/；
- 页面内弹出预览，可下载或关闭。

## 实现

- POST /api/screenshot（带口令/CSRF）。
- Windows 使用 PowerShell/.NET System.Drawing，不引入新 Python 依赖。
- 只写 outputs/screenshots/，不删除/覆盖产物。

## 验证

- 直接调用截图函数生成 PNG 成功。
- 前端快捷键触发并显示预览。

## 静态缓存

2.1.32-screenshot
