# 前沿路线 · 第 160 轮：写锁重试抖动 3/3

## 新能力

write_file 锁退避加入 50%–150% 随机抖动：
wait = base * 2^attempt * (0.5 + random())

目的：减少多写者同时重试的同步碰撞。

## 回归

backoff 用例 3/3：
- 短持锁退避成功 ✅
- 内容正确 ✅
- 活锁重试耗尽 write_locked ✅

## 发布

APP 2.16.542
warnings=[]
pending=0
余额 ¥7.85

## 限制

- 抖动范围固定；未做 decorrelated jitter
- 无随机种子记录，失败难复现
- 仍未解决“重试者全被拒”的吞吐问题