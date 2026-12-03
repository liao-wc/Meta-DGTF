# 前沿路线 · 第 147 轮：pid 复用防护 4/4

## 新能力

写锁内容升级为 pid + 进程启动时间 + ts：
- 存活 pid 但启动时间不匹配 → 判定 pid 复用，立即回收
- 同进程重入 → write_locked（same_process=true）
- 死 pid → owner_dead 回收
- 无锁正常写

## 评测

1. 存活 dummy + 假启动时间 → 复用回收 ✅
2. 同进程锁 + 正确启动时间 → 拒绝 ✅
3. 死 pid → owner_dead 回收 ✅
4. 无锁写入 → 正常 ✅

4/4 = 100%（CI 51.0–100）

## 发布

APP 2.16.532
warnings=[]
pending=0
余额 ¥12.77

## 限制

- 依赖 psutil 取启动时间；缺失时退化为仅 pid
- 外部进程仍不遵守锁