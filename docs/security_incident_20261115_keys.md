> 历史修复完成（2026-11-16）：已 graft+filter-repo 重写并 force push；详见 docs/security_history_cleanup_20261116.md。旧 Key 轮换仍需人工。

# 安全事件记录：归档明文密钥（2026-11-15）

## 发现

对已跟踪文件做密钥模式扫描时发现：

- 归档目录 archive/v1_history_20261023 下 35 个历史 Python 文件含
  sk- / ghp_ / webhook 形式的明文凭据；
- 这些是历史归档文件，不在当前运行时使用路径上；
- 本轮未将任何密钥值输出、外发或写入新文件。

## 已处理

1. 对 35 个已跟踪文件做工作树脱敏，替换为 REDACTED_SECRET。
2. 新增 scripts/secret_scan.py，扫描 tracked files 并失败退出。
3. 将 secret_scan 接入 acceptance_cycle（--skip-secret-scan 可跳过）。
4. 当前扫描结果：tracked_secret_hits=0。
5. 文件完整性检查通过。

## 未处理（需人工授权）

1. git 历史中仍保留旧值，工作树脱敏不改变历史。
2. 禁止 agent 自行 force push / reset --hard / 改写共享历史。
3. 建议用户：
   - 轮换 DeepSeek / GitHub / 飞书全部暴露过的 Key；
   - 授权后使用 git filter-repo 重写历史并协调所有并发会话重新 clone；
   - 复核 token 使用记录。

提案：prop-manual-85f057be49（high）。

## 结论

工作树已止血，历史清理与密钥轮换必须由人工执行。
