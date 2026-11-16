> 已修复（2026-11-16）：graft+filter-repo 重写历史并 force push；当前 fsck=0。记录见 docs/security_history_cleanup_20261116.md。

# git 仓库完整性事件（2026-11-15）

## 现象

git fsck 报：

- commit 0220fc6b6bd25f134bb74a292bc327da5f9f27ab 的 parent
  4e744839387af873449f20b2fecfd26ee4038e8a 缺失；
- 该 commit 位于 main 历史；
- 另有大量悬空 tag/commit/tree（仅报告，未清理）。

## 影响

1. filter-repo 无法执行历史密钥清理：
   fast-export: Could not read 4e744839...
2. git log 在断点附近可能提前结束；
3. 远端 origin 也未发送该对象：
   git fetch origin 4e744... -> 未发送所有必需对象。

## 已尝试

- git fetch origin --tags --prune：获取了部分新分支，未恢复缺失对象；
- 按哈希 fetch：失败；
- 镜像克隆 + filter-repo：失败，镜像已清理；
- 合成仓库验证 filter-repo 规则本身有效。

## 未做

- 未删除/改写 main 或任何历史 ref；
- 未执行 filter-repo 主仓库；
- 未 force push。

## 已验证的修复路径（镜像内，本地不再缺对象）

在 dgtf_memory/security_history_mirror2.git 上：

1. git replace --graft 0220fc6b（将缺失 parent 截断为根）；
2. filter-repo --replace-text 规则 --force；
3. 结果：fsck rc=0；全历史密钥模式匹配0；HEAD 树与主仓库仅规则文件注释行不同；
4. 主仓库未改写，镜像保留在 dgtf_memory（gitignored）。

注意：filter-repo 会把 replace-text 文件中的 # 注释行也当作 literal 规则，
正式执行前应先生成去掉 # 注释的临时规则文件。

## 已准备脱敏恢复副本

路径（gitignored）：

dgtf_memory/security_sanitized_checkout

验证：

- git fsck rc=0；
- 无历史密钥模式命中；
- git status clean；
- python -m compileall dgtf_app dgtf_engine scripts rc=0。

切换主仓库（需用户授权，勿由 agent 执行）：

1. 备份当前 .git；
2. 用该 checkout 的 .git 替换；
3. 设置 origin 为 GitHub 并确认工作树；
4. 历史已重写，推送需 force，仍由用户执行。

## 修复方案（需人工选择）

1. 从其他完整 clone / 备份 / 协作方仓库找回对象 4e744...；
2. 若对象不可恢复，授权对 0220 做 graft/重写，将断点之前历史截断；
3. 或由远端维护者修复后重新 fetch；
4. 修复前不要执行 filter-repo 历史清理。

## 验证

- 工作树与当前 HEAD 正常；
- App 2.11.236 门禁不受影响；
- 但历史完整性未恢复。
