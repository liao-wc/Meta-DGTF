# App V2.15.52（2026-11-20）

## 受控源码交付
- 新增 source_delivery：独立 git worktree 改源码 → 测试 → 提交 → 可选合并。
- 安全边界：只允许源码/测试/脚本/文档目录；拒绝绝对路径和 .. 穿越；
  测试命令只允许 python/py/git；merge 前要求主工作区干净且测试通过。
- 新增 API：POST /api/super_agent/source/deliver（confirm=DELIVER）。
- 真实交付：dgtf_super_agent/src/source_delivery_smoke.py 在独立 worktree 写入、py_compile 通过、提交；
  主工作区未受影响。
- 单测：2 tests PASS（含真实 git worktree 创建/提交/合并/拒绝穿越）。

## 验证
- source_delivery tests PASS
## 修正（2.15.53）
- source/deliver 路由同时注册到 do_POST；此前只在 GET 命中，POST 返回 404。
- API 实机验证：worktree 写入 source_delivery_smoke.py、py_compile 通过、提交 a5c86d8a、diff 可见。
- merge 因主工作区有未提交改动被安全拒绝（root_dirty），符合设计；提交后复验合并。
