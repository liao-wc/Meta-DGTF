# 第56轮：代码搜索稳定性 + 缓存单测，全套 957/0

## 本轮修复

- 代码搜索在系统负载下从仓库根扫描偶发超时 → 测试间歇失败。
- 改为：先扫核心目录（dgtf_app/dgtf_super_agent/scripts），
  未命中再扫根目录；rg 超时 12s→20s。
- 效果：chat 测试 57 passed，仅 6.4s。

## 新增缓存单测

- cache TTL 过期；
- cache 容量上限/LRU；
- cache key 空白归一化。

## 验证

- SA 全套：957 passed / 1 skipped / 0 failed（302s）。
- 对话评测：31/31 PASS（上一轮）。
- fast_gate：42/42 PASS。
- App 2.16.367，health warnings=[]，余额 ¥10.96。
- guard：project_ok=True，仅 app_flapping/external_automation_action（低风险）。
- 本轮未重启 App；代码搜索优化待下次批量部署。