# App V2.16.113（2026-11-24）

## 修复主屏快捷入口 CSP 阻塞
- 上一版 viz-quick-btn 使用了 inline onclick，被 CSP script-src 'self' 拦截。
- 改为 app.js addEventListener，浏览器 SEVERE 清零。
- UI 自动化回归恢复 ok=true。