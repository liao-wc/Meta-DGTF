# 第65轮：热记忆压缩脚本单测

## 新增测试

- test_compact_hot_memory_apply：
  - semantic 同 key 只保留最新（s5）；
  - episodic 只保留最近 10 条（e20..e29）；
  - 其余 25 条进入 archive（不删除）；
  - manifest 生成。
- 1 passed。

## 状态

- App 2.16.370，health warnings=[]。
- app_selftest 626/0；P0/P1/P2 21/0；fast_gate 42/42。
- 本轮不重启。