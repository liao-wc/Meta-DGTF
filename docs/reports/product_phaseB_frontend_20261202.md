# SA 全栈产品开发能力 · Phase B：前端脚手架 + 浏览器 E2E

## 已实现

- 前端脚手架：`创建前端项目 <name>`
  - index.html / styles.css / app.js / favicon.svg
  - scripts/build.js（零依赖构建到 dist）
  - package.json（build/test）
  - README.md / ACCEPTANCE.md
- 浏览器 E2E：`对 projects/<name> 做浏览器 E2E`
  - 本地 127.0.0.1 临时 HTTP 服务；
  - headless Edge + Selenium；
  - 检查标题、正文、按钮、点击计数、控制台 SEVERE；
  - 输出截图 docs/reports/frontend_e2e_*.png。

## 真实证据

```text
创建前端项目      ok（7 个文件 + favicon）
pnpm run build    BUILD_OK
浏览器 E2E        5/5 PASS
  title            demo app · SA Frontend
  counter_click    0 -> 1
  console_no_severe []
  截图             docs/reports/frontend_e2e__sa_eval_fe_b36c41_20261202_125602.png
```

## 验证

- chat 单测：68 passed；
- dialogue eval：41/41 PASS（frontend_scaffold/frontend_e2e）；
- fast_gate：42/42 PASS；
- App 2.16.376，health=[]。

## 边界

- 当前为零依赖静态前端；Vite/React 脚手架与 dev server HMR 留待后续；
- E2E 依赖本机 Edge/Selenium（不可用时明确失败/跳过）；
- 不自动发布。

## 回滚

- 回滚：git revert 本提交 + 发布上一版；
- 脚手架只写 projects/<name>，E2E 使用临时端口，不修改运行中 App。