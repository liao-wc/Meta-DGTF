# 前沿路线 · 第 66 轮：审计哈希链与篡改检测

## 新能力

- _audit 写入 prev/hash（sha256，含前一条 hash）
- verify_audit：逐条校验 hash 链
- API：/api/agent/goals?action=audit&verify=1
- 兼容历史无 hash 的 legacy 行

## 单元验证（临时文件，不污染真实日志）

- 2 条 hashed 行：ok=true checked=2
- 篡改第 2 条 event：ok=false broken=line2 hash_mismatch

## 真实日志验证

- 发布前：checked=0 legacy=3 broken=[]
- 创建/批准一个测试目标后：checked=2 legacy=3 broken=[]
- API 返回 ok=true

## 预算

余额 ¥1.41，零付费（仅本地 SQLite/文件）

## 环境

APP 2.16.490
warnings=[]
pending=0
余额 ¥1.41