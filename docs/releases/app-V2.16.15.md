# App V2.16.15（2026-11-23）

## 操作录制 / 回放
- record_start：pynput 全局监听鼠标、滚轮、键盘。
- record_stop：保存 JSON 到 dgtf_memory/desktop/recordings/。
- record_replay：按原始时间轴回放；支持 speed。
- record_list / GET /api/desktop/recordings。

## 用法
```text
开始录制 演示
停止录制
回放录制 演示
列出录制
```

## 实测
- 录制 13 个事件，时长 5.0s。
- 首跑输出 clicked:GOV RECORDED TEXT。
- 回放 13 个事件，4.38s，输出 clicked:GOV RECORDED TEXT。

## 安全
- 录制/回放属于交互动作，要求完全权限并审计。
- 指定名称不存在时不会静默回放最近一条。
## App 实机端到端
- 开始录制 1.31s。
- 点击输入框、输入 APP RECORDREPLAY 123、点击按钮。
- 停止录制：105 事件，6.31s，输出 clicked:APP RECORDREPLAY 123。
- 重开窗口回放：7.85s，输出 clicked:APP RECORDREPLAY 123。
