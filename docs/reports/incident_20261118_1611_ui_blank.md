# 事故报告：App 整页白屏 / 按钮无响应（2026-11-18 15:43–16:10）

## 结论（一句话）

15:49 提交 `4a3e85ac`（autonomy App 自主 UI）在 `dgtf_app/static/app.js` 里把
`rows.join('\n')` 写成了**字符串内的真实换行**，导致 app.js 解析失败（SyntaxError），
整份前端脚本不执行 → 侧边栏北斗、Agent 灯、读数台、所有按钮全部失效。
已在 16:05 修复并升版 2.15.2 强制刷新缓存。

## 时间线

| 时间 | 事件 |
|---|---|
| 15:43 | app.js / index.html 更新（自主任务 UI） |
| 15:49 | 提交 4a3e85ac |
| 16:03 | App 重启（进程 7288），用户侧页面脚本全挂 |
| 16:03–16:05 | 复现：`toggleDshMode is not defined`、北斗 0 星；node --check 定位 18601 行 |
| 16:05 | 修复 `rows.join('\n')`；node --check 三文件 PASS |
| 16:06 | 升版 2.15.2、静态 ?v=2.15.2-release（no-store 已确认，刷新即生效） |
| 16:07 | ui_automation_check 13/13 PASS；App 全检复跑 |
| 16:10 | fast_gate 37/37 PASS（顺带修掉 readme_numbers 自我死锁） |

## 根因

```js
// 坏（4a3e85ac 引入，字符串跨行 → 未闭合）
$goals().textContent = rows.length ? rows.join('
')
  : '暂无目标；…';
```

浏览器对 app.js 的解析在 18601 行失败，后面的所有函数定义都没有执行；
因此 `document.querySelectorAll('.bd-row')` 为 0、`toggleDshMode` 不存在。

## 修复

1. `rows.join('\n')` 恢复转义换行（app.js 单行 diff，3 行 → 1 行）。
2. 版本 2.15.1 → 2.15.2：APP_VERSION、静态 `?v=2.15.2-release`、README/PROJECT_LAYOUT/NAMING、
   `docs/releases/app-V2.15.2.md`、CHANGELOG。
3. 顺带修复 `scripts/app_full_check.py` 的单次超时判红：App 256 线程 + GIL 下，
   重请求（dashboard 235KB）偶发把 `/api/config` 拖过 20s（实测 20.0s，重试 2.3s 即 200），
   现在超时后先退避重试一次（超时翻倍），两次都失败才算硬失败。
4. 顺带修复 `scripts/sync_readme_numbers.py` 的自我死锁：readme_numbers 读取的是**上一轮**
   fast_gate 证据；上一轮失败会把 README 正确的 37/37 判成应为 36/37，导致修好之后
   反而永远过不了门。现在失败轮不采信其 passed，用当前检查项总数作为应达值。

## 验证

- `node --check`：app.js / app.v1.js / theme-boot.js 全 PASS；
- `scripts/ui_automation_check.py`：13/13 PASS（北斗 7 星、Agent 灯、DSH 开关、读数台、无 SEVERE）；
- `/api/ping`、`/api/health` 200；首页 81,683B、app.js 897,881B 正常；
- `scripts/app_version_check.py`：2.15.2 PASS；`file_integrity_check.py`：0 bad；
- `fast_gate.py`：37/37 PASS；`audit_snapshot_numbers.py`：23/23 PASS；
- App 全检（加重试后）：ok=true、57 项、fails=[]；
- 服务端实测：served app.js 含 `rows.join('\n')`、index.html 全部 `?v=2.15.2-release`（无 2.15.1 残留）。

## 前端语法前置门禁（用户要求，已落地）

1. 新增 `scripts/js_syntax_check.py`：node 自动发现（DSH_NODE → PATH → DSH 内置 runtime → node_modules）；
   支持 `--staged` / `--files` / `--quiet` / `--json-out`；找不到 node 时 fail-open 并显式 skip。
2. `.githooks/pre-commit`：暂存区有 `.js/.mjs` 时先跑 `js_syntax_check.py --staged`，
   失败直接 BLOCK，不再等 fast_gate 全量跑完才报。
3. `fast_gate.py` 的 `compile_app`：除了 py_compile 3 个 App 入口文件，还调用上述检查覆盖
   `dgtf_app/static/*.js`；**检查总数仍为 37**（并入既有判据，不制造文档数字级联）。
4. 已运行 `scripts/install_git_hooks.py` 安装（此前 `.git/hooks/pre-commit` 实际未安装，
   等于这道门一直没生效）。
5. 实测：坏样例（字符串内真实换行）被 staged 时 hook 退出 1 并打印 SyntaxError；
   无暂存时退出 0；`compile_app` 输出 `js_syntax: 3 files, 0 bad`。

## 用户操作

- **强制刷新页面（Ctrl+F5）**即可恢复；服务端已用 no-store，无需清缓存。
- 运行进程仍报 2.15.1（APP_VERSION 在导入时读取）；如需界面版本号显示 2.15.2，
  用 `scripts/start_app.ps1 -Restart -KeepToken` 重启（保留当前口令，避免已打开页面掉登录）。

## 待办 / 风险

- ✅ 已接入 `node --check` 前置门禁：`scripts/js_syntax_check.py` + `.githooks/pre-commit` +
  `fast_gate.compile_app`，并用坏样例验证会 BLOCK。
- `/api/dashboard` 首访 3.6–12.2s，属既有性能问题，与本事故无关。
- 运行进程版本号与源码版本号在重启前会不一致（已知、可接受）。
