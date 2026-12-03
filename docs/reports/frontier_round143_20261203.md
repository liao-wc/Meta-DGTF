# 前沿路线 · 第 143 轮：write 排他锁 4/4

## 新能力

write_file 写入前创建 <path>.agent.lock（O_CREAT|O_EXCL）：
- 锁已存在 → error=write_locked，不写文件
- 成功后 finally 删除锁

## 评测

1. 手动持锁 → write 被拒，文件未写 ✅
2. 释放锁后 → write 成功 ✅
3. 写完锁自动释放 ✅
4. 内容正确 ✅

4/4 = 100%（CI 51.0–100）

## 发布波折（诚实）

- app_release 又遇 .app_release.lock 失败
- version_same：源码/文档被回退到 527，运行中 App 也是 527
- 手动同步 server.py + README/CHANGELOG/PENDING/app_version_latest 到 528
- app_version_check 通过后重启进程
- 最终 APP 2.16.528，warnings=[]，pending=0，余额 ¥14.05

## 限制

- 锁只防 agent 自身并发写，外部进程不遵守锁
- 崩溃可能遗留锁文件，需要清理机制