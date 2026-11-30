# SA 自迭代路径校验（Round 139，2026-11-30）

## 问题
```text
自迭代 propose 改 tmp/ 下的文件：
  tmp/ 被 gitignore，worktree commit 失败，
  只返回模糊的 commit_failed。
```

## 修复
```text
propose 阶段对每个 change 文件跑 git check-ignore：
  ignored=true → 立即返回 path_ignored，
  附 file/hint，不再创建 worktree。
```

## 实测
```text
propose(tmp/self_iter_ignored.md)：
  ok=false
  error=path_ignored
  file=tmp/self_iter_ignored.md
  hint=自迭代只能改被 git 跟踪/可提交的路径

受控 docs/ 路径 e2e 仍正常（此前已验收）。
```

## 边界
```text
仅自迭代路径校验；普通模式未动。
```

## 当前
```text
App：2.16.175
warnings：[]
```