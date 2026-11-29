# Meta-DGTF App V2.16.164

## 改进

- `/api/quick/answer` 改为云臂优先：
  deepseek-chat 直连，12s 超时，失败回退本地 forge 4B。
- 实测：
  本地 forge 4B：38s；
  云臂：1.07s。

## 说明
```text
本地 4B 在 CPU 上对“你好”这种快答太慢；
云臂可用时优先云，云端不可用仍能本地兜底。
```