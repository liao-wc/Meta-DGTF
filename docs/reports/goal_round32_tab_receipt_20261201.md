# 目标第32轮：测试标签回执完整性

## 修复

- TestTabGuard.close_owned 记录 closed_ids。
- close_all 回执 closed 包含所有已关闭 owned tab，并新增 closed_now。
- 只关闭 owned tab，用户标签不参与。

## 测试

- test_test_tab_guard.py：4 passed。
- 早期 close_owned 后回执 closed=[tab] 已验证。

## 状态

- App 2.16.228；目标保持 active。