# App V2.16.19（2026-11-23）

## M3 受控自我迭代
- 新增 self_iteration.py：worktree → 编译/测试 → ApprovalStore 待批 → 合并/回滚。
- 稀疏 worktree，只检出变更目录，避免整库检出卡死。
- 主工作区有未提交改动时拒绝合并（main_dirty），避免混入无关改动。
- 合并提交禁用 1Password 签名并 `--no-verify`（测试由调用方负责）。
- 回滚使用 `git revert -m 1`，保留可审计历史。

## API/UI
- GET /api/self/iterations
- POST /api/self/iterate：propose/decide/rollback/list
- App 自我面板显示迭代记录，待批项可批准/拒绝。

## 实测
- 实际项目 API：提案进入 pending_approval，主文件不变；拒绝后工作区丢弃。
- 隔离干净 clone：提案 pending → 批准 merged → 回滚 rolled_back，文件最终不存在。
- test_self_iteration 5 PASS（含 dirty-main 拦截）。

## 边界
- 当前主工作区有大量未提交改动，真实合并会安全拒绝；需要先清理/提交后再合并。