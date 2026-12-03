# 前沿路线 · 第 140 轮：read_file 基线 4/4

## 新能力

read_file 首次读取文件时：
- 若 ledger 无该文件哈希，记录当前哈希作为基线
- 之后外部修改文件 → write_file 默认拒绝
- force=true 仍可覆盖

## 评测

1. 创建文件 ORIG，read_file → 记录基线 ✅
2. 外部追加 EXT
3. write_file 无 force → external_change_detected ✅
4. 内容保持 ORIGEXT；force=true 后写入 NEW ✅

4/4 = 100%（CI 51.0–100）

## 发布

APP 2.16.527
warnings=[]
pending=0
余额 ¥15.79

## 限制

- 只有“读过的文件”才有基线
- 读后外部修改再被 agent 读一次会刷新基线
- 并发窗口仍存在