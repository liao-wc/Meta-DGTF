# 四层 Probe 刷新失败：case 0 超时

日期：2026-11-13 14:56

## 复跑

命令：

python scripts/local_model/probe_layer_goals.py --fresh-playbook

## 结果

- dry-run 预检：23/23 PASS
- 本地服务 8772/8773 在线
- fresh playbook：outputs/_e2e_local/_probe_pb/20261113_143614
- CASE route=0：引擎退出码 None，墙钟 900.1s，TIMEOUT 900s
- 为避免继续占用串行锁与时间，在 case 1 启动后终止任务。

## 结论

旧 probe 证据仍停留在 V2.3.1，不是没有跑，而是当前 V2.4.1 在本地模型链路上单 case 超过 900s。

## 影响

- 发布门禁“四层 probe 全绿且版本对齐”继续 FAIL。
- 证据时序“probe 早于当前引擎构件”继续 FAIL。
- 需要先解决本地模型链路性能/超时，或单独安排 GPU 窗口重跑。

## 补充：陈旧问题锁已修

发现 outputs/_locks 下问题锁 owner pid 已死但 6 小时内不清理，导致同一问题后续引擎直接 exit=2。
已在 dgtf_engine/dgtf_v2/concurrency.py 修复：owner 进程不存在时立即清理锁目录。
单测：陈旧锁 acquire=True，能正常释放。

修复后重试 case0（--rounds 1 --timeout 300）仍 TIMEOUT 300s，说明本地模型链路本身仍慢，不是锁问题。

## 本地链路恢复

清理本地模型孤儿进程后 8772 意外退出，已按原方式重启 dgtf_local_llm.service：
- 8772 ready，model=Qwen2.5-0.5B-Instruct，gpu_mem≈2010MB
- 8773 shim 正常
- 简单 chat 延迟从 6226ms 降到 1544ms
- 但 case0 单跑仍在 300s 超时，说明四层目标链路本身耗时较长，需要更长超时或性能优化窗口。

## 未修改

- 未覆盖 outputs/_e2e_local/_layer_goals_probe_latest.json（失败不写绿证据）。
- 未删除任何日志或产物。
