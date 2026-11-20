# App V2.15.94（2026-11-20）

## Round 22（修复架构 E2E 误路由 + 验收红项）
- `looks_like_control()` 原来只要任务文本命中**一个视图别名**就判为控制操作：
  「架构E2E演练：确认 11 层与发布产物」因含「产物」被误判成「打开产物库」，
  dry_run 走 ActionRuntime 而不是架构 dispatch ⇒ `sa_arch_e2e` 全量验收判红
  （此前该步骤因服务离线一直 SKIP，首次实跑暴露）。
- 新规则：视图别名 + 明确 UI 意图动词（打开/查看/切到/刷新…）才算控制；
  或任务本身是 ≤8 字的纯视图名（如「产物库」）。操作别名（重启/刷新…）不变。
- 复跑 `scripts/test_sa_arch_e2e.py` 验证架构 dispatch 路径。

## 验证
- 控制分类单测 7 例（E2E 长任务→False；打开/查看/重启→True）。
- 收尾跑 App 全检 / 系统检查 / fast_gate / perf gate。
