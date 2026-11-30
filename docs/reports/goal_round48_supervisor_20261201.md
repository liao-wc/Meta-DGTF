# 目标第48轮：App 自动恢复链路检查

## 运行态

- app_service_supervisor.py：pid6728，interval=10s。
- hybrid_chain_watchdog.py：pid17300，interval=20s。
- App server：pythonw，当前健康。

## 日志行为

- App 掉线时 supervisor 先记录 defer restart（autonomy chief online）。
- 若 96s 后仍 down，supervisor fallback 拉起。
- 说明不是无人值守，存在兜底恢复。

## 状态

- App 2.16.232；health warnings=[]；目标保持 active。