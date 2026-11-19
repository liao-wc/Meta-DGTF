# App V2.15.34（2026-11-19）

## app_read 结构化权限模型
- 新增 read_policy.py：LOW / MEDIUM / DENY 三级分类。
- app_read 只允许 allowlist 路径；medium 标注 risk=medium。
- 禁止用户/凭据/Shell/文件系统/CSRF/截图等路径。
- 禁止 query 里的 token/password/secret/api_key/key。
- 危险关键词不再作为唯一防线，改为前缀+风险+query 三层。

## 验证
- SA 全量 461/461
- App 自测 517/0