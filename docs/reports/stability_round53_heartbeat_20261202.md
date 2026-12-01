# 第53轮：直连进度心跳（修复 359–361 直连跳过 bug）

## 真实问题链

- 359 加入进度心跳，但 server 导入的是 threading as _threading；
- 心跳使用未定义的 threading → NameError 在直连 try 内被吞；
- 结果：359–361 期间纯对话直连被跳过，退回 DSH（长等待）。

## 根因与修复

- 修复：心跳改用 _threading.Event / _threading.Thread；
- 进程内 _DIRECT_HEARTBEAT 覆盖表 + 状态端点合并；
- 每 2s 更新 phase=direct / elapsed_s；结束后清除；
- App 2.16.362 部署。

## 真实 E2E

  短问题：4.9s done，心跳 0→2.0s
  长问题：21.1s done，心跳 0→2→4→6→8→10→12→14→16→18.3s
  结束后 progress 清空

## 回归

- 对话评测：28/28 PASS。
- fast_gate：42/42 PASS。
- App 2.16.362，health warnings=[]。
- guard：app_restart_hot（本轮多次发布重启，会衰减）
  + external_automation_action（人工门 backup_password，low）。
- 余额 ¥12.25。