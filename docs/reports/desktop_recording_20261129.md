# 桌面录屏能力（2026-11-29）

## 工具
```text
desktop_record：
  action=clip  → 固定秒数录屏，退出时正常封装
  action=start → 后台 ffmpeg gdigrab 录制
  action=status → 当前是否录制/pid/path
  action=stop  → 结束并落盘
```

## 技术选择
```text
编码：ffmpeg gdigrab + libx264 + yuv420p
长录屏：MPEG-TS 流式封装（终止时仍可播放）
  原因：MKV 被 terminate 时可能只写 header，实测 0 字节；
  MPEG-TS + flush_packets/muxdelay 0 可在 3–4s 内落盘。
```

## 验收
```text
clip：3 秒，clip_bytes≈277KB
start/status/stop：5 秒，long_bytes≈297–324KB
desktop_record：ok=true
mcp_acceptance_suite：全部 ok
```

## 用法示例（自然语言）
```text
录屏 5 秒
开始录屏
停止录屏
```