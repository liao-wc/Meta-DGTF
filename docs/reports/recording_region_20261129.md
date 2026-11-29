# 录屏区域录制（Round 71，2026-11-29）

## 新增参数
```text
desktop_record：
  x / y / width / height 可选，传 width+height 即区域录制
  ffmpeg gdigrab：-offset_x -offset_y -video_size WxH
```

## 验收
```text
clip 3s：363,052 bytes
region 2s（640×480 @100,100）：127,047 bytes
start/status/stop 5s：576,596 bytes，recording=true
desktop_record：ok=true
```

## 手册
```text
playbook_tools=32 / desktop_tools=21 / missing=[]
示例：区域录屏 640x480 @100,100 时长3秒
```

## 说明
```text
纯视频、不含系统音频；
长录屏用 MPEG-TS 避免 terminate 时丢数据。
```