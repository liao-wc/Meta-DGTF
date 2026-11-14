# App V2.11.215 发布说明

日期：2026-11-14
主题：监督器误杀阈值放宽

## 问题

全量验收高负载时，supervisor 的 ping 超时 3s、连续 6 次失败（约 60s）
就 kill App。App 可能只是短时慢，导致误杀并把正在跑的套件级联打断。

## 修复

- ping 超时 3s → 5s；
- 连续失败 6 → 12 次（约 2 分钟）才执行 kill；
- 保留 hung 自愈能力，降低误杀概率。

## 验证

supervisor py_compile PASS；需重启 supervisor 后由全量 34 复跑验证。

版本号 2.11.214 → 2.11.215，缓存标记 2.11.215-supervisor-tolerance。
