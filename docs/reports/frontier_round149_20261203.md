# 前沿路线 · 第 149 轮：锁运维 API 3/3

## 新能力

App API：/api/agent/locks
- action=status&path=... → 锁状态（exists/owner/age/alive）
- action=clean&path=...&force=1 → 清理锁

## 验证（真实 HTTPS API）

1. 写入死 pid 锁 → status exists=true，owner_alive=false ✅
2. clean force=1 → cleaned=true ✅
3. 再 status → exists=false ✅

3/3 = 100%（CI 43.8–100）

## 发布

APP 2.16.535
tools=51
warnings=[]
pending=0
余额 ¥12.03

## 意义

锁从“内部工具”变成“可远程运维的 API”，
后续可接 /autonomy 页面按钮。

## 限制

- 需要 token；无鉴权分级
- 只操作 workspace 内路径
- 未做操作审计入库（仅 HTTP 访问日志）