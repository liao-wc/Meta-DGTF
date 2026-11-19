# App V2.15.2（2026-11-18）· 热修：自主任务卡片 JS 语法错误导致整页脚本失效

## 现象

- 打开 App 后侧边栏北斗七星不渲染、Agent 灯为空、读数台无内容；
- 控制台报 `toggleDshMode is not defined`，任何按钮都不响应（app.js 整体未执行）。

## 根因

- 15:49 提交 `4a3e85ac`（autonomy App 自主 UI）在 `dgtf_app/static/app.js` 里把
  `rows.join('\n')` 写成了**字符串内真实换行**：

  ```js
  $goals().textContent = rows.length ? rows.join('
  ')
  ```

  对 JS 解析器而言这是未闭合字符串 → `SyntaxError: Invalid or unexpected token`
  → 整个 app.js 不执行，所有全局函数（含 toggleDshMode）都不存在。

## 修复

- 恢复为 `rows.join('\n')`；
- `node --check` 校验 app.js / app.v1.js / theme-boot.js 全部 PASS；
- 版本 2.15.1 → 2.15.2，静态 `?v=2.15.2-release` 强制浏览器重新拉取 app.js，避免继续命中缓存里的坏脚本。

## 验证

- `scripts/ui_automation_check.py`：13/13 PASS（北斗 7 星、Agent 灯、DSH 模式开关、读数台、无浏览器 SEVERE）；
- `/api/ping`、`/api/health` 200；首页 81,683B、app.js 897KB 正常返回；
- `scripts/app_version_check.py`：2.15.2 PASS；`file_integrity_check.py`：0 bad。

## 边界

- 只改静态前端一行 + 版本串；后端与自主循环 API 逻辑未动。
- `/api/dashboard` 首访仍偏慢（实测 3.6–12.2s），属性能问题，另行处理，不是本次白屏根因。
