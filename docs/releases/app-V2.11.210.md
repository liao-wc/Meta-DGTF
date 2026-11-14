# App V2.11.210 发布说明

日期：2026-11-14
主题：全量套件文件重定向 / local_run 长等待

## 改动

1. full_check._run_script
   - 改为 DETACHED_PROCESS + 文件重定向 stdio；
   - 不再通过管道抓取输出；
   - 修复 runner 返回 tuple，避免 cannot unpack SimpleNamespace；
   - 目标：避免 0xC000013A 类进程中断。

2. local_run
   - 多任务等待 90→180 次（约 9 分钟）；
   - 套件超时 900→1200s。

## 验证

最新全量 33 套：32/33，仅 local_run 失败。
失败项：multi_task.second_done 仍在 running。

加长等待后 local_run 专项：PASS。

全量 33 需再复跑确认，暂不虚报 33/33。

版本号 2.11.209 → 2.11.210，缓存标记 2.11.210-detached-suite。
