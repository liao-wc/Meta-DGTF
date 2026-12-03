# 前沿路线 · 第 139 轮：write_file 外部修改保护 4/4

## 新能力

write_file 写入前对比 ledger 哈希：
- 文件被外部修改 → 默认拒绝
  error=external_change_detected
- force=true 才允许覆盖
- append_file 后更新 ledger

## 评测

1. 首次写 A → ok ✅
2. 外部追加 EXT → write_file B 被拒绝，内容仍 AEXT ✅
3. force=true 覆盖 C → ok ✅
4. 最终内容 C ✅

4/4 = 100%（CI 51.0–100）

## 发布

APP 2.16.526
warnings=[]
pending=0
余额 ¥15.98

## 限制

- ledger 仅记录 agent 最近写入；首次写前存在的文件无基线
- 外部修改后强制 force 仍可覆盖
- 未覆盖并发写/删除/重命名