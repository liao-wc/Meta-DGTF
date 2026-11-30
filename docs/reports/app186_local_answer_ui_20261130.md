# App 2.16.186 本地快答 UI 验收（2026-11-30）

## 新增
```text
SA 任务面板“本地快答”按钮：
  读取目标框问题；
  调 /api/sa/local_answer；
  日志显示 backend/ms/答案；
  不调云端。
```

## 验收
```text
服务端 LOCAL_BTN=True
API 实测：3.58s，local_hybrid，答案正确
App 自检：618 PASS / 0 FAIL
App：2.16.186
warnings：[]
```