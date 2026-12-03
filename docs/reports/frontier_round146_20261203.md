# 前沿路线 · 第 146 轮：锁持有者存活检测 3/3

## 新能力

写锁文件记录 pid：
- _pid_alive(pid)：psutil/ctypes（Windows）/os.kill（POSIX）
- 持有进程已死 → 立即回收，owner_dead_recovered=true
- 持有进程存活 → 即使超时也不抢

## 评测

1. 死 pid 999999 → 立即回收并写入 ✅
2. 存活 dummy 进程 + 1 小时旧锁 → 仍拒绝，owner_alive=true ✅
3. 无锁写入 → 正常 ✅

3/3 = 100%（CI 43.8–100）

## 过程

首版用 os.kill(pid,0) 在 Windows 有误杀风险；
改为 psutil/ctypes 安全检测。
首版存活 owner 被超时分支误回收；
修复 elif 条件（alive=true 不回收）。

## 发布

APP 2.16.531
warnings=[]
pending=0
余额 ¥13.21

## 限制

- pid 复用风险：死进程 pid 被新进程复用时误判存活
- 锁只防 agent 内部；外部进程不遵守