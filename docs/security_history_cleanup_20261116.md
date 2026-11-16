# git 历史修复与脱敏执行记录（2026-11-16）

## 用户授权

用户明确授权修复主仓库缺失对象 4e744839，并授权 force push 完成历史清理。

## 执行

1. 备份原 .git：dgtf_memory/git_backup_pre_repair_20261116_0820（约 1.45GB）；
2. 新建镜像 repair_mirror_250.git；
3. 对缺失 parent 的 commit 0220fc6b 执行 git replace --graft，截断缺失链接；
4. 使用去注释规则 filter-repo 重写全部历史：
   - sk-/ghp_/webhook 模式替换为 REDACTED_SECRET；
   - 3217 commits 重写完成；
5. 校验脱敏镜像：
   - git fsck rc=0；
   - 历史密钥模式命中 0；
   - main tree 与原工作树完全一致；
6. 用脱敏仓库替换主仓库 .git；
7. force push：
   - main -> 6085e95d（forced update）；
   - 全部 tag 已推送脱敏版本；
   - update-manifest、dependabot/pip/openai-3.48.0、dependabot/pip/torch-2.15.0 已强制更新；
8. 远端验证：origin/main = 6085e95d，与本地 HEAD 一致。

## 当前状态

- 主仓库 git fsck rc=0；
- 当前 HEAD 6085e95d（2.11.250）；
- 工作区 336 条并发未提交修改保留，未被 reset；
- 原 .git 仍保留为 .git.corrupt_20261116 与 backup 目录，可回滚。

## 仍需人工

- 旧 Key 轮换（DeepSeek/GitHub/飞书）尚未执行；
- GitHub 服务端旧对象 GC 时间由平台决定，旧提交可能短期仍可通过缓存访问。
