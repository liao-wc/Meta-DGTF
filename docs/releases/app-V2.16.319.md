# Meta-DGTF App V2.16.319

## 根治主会话污染 + 本地执行快路

- App 本地对话禁止回退主 DSH 会话；创建失败明确报错。
- 简单 python print 算术由 SA 本地安全求值（sandbox AST），不依赖 DSH。
