# App V2.15.7（2026-11-18）

## DSH 纳入 SA 外围守护
- sensors 新增 dsh：读取 /api/dsh/health，异常 dsh_down 进入 policy。
- guard 新增 restart_dsh：App 在线且 DSH 不健康时按 300s 冷却尝试拉起；
  已有 GUI 进程时不重复启动。
- App 内线程不重复重启 DSH；独立 daemon 负责。
- /api/autonomy/status 暴露 dsh 健康。

## 验证
- SA 全量单测 337/337 PASS（skipped=1）
- fast_gate 37/0
- App 2.15.7
