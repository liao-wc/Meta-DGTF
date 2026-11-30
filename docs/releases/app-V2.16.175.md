# Meta-DGTF App V2.16.175

## 改进（SA 专属链路）

- `/api/super_agent/unified/run` 显式 `backend=cloud` 短任务直接走云臂：
  deepseek-chat 快答，直接返回 done + backend=cloud；
  不再落审计长链（此前 51s+ 卡在 pass 6/6）。

## 实测
```text
task=用一句话说明 1+1 等于几，并说明你使用的模型
backend=cloud
  729ms
  status=done
  backend=cloud
  model=deepseek-chat
  final=1+1等于2；我使用的模型是DeepSeek最新版。
```

## 说明
```text
只对显式 backend=cloud 且短任务生效；
其它任务链/普通模式未动。
```