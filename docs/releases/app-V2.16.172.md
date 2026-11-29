# Meta-DGTF App V2.16.172

## 改进（SA 专属链路）

- SA unified 入口增加 Word 写/读进程内快路径：
  `用 Word 在 x.docx 写入 ...` → desktop_office write + 回读校验
  `用 Word 读取 x.docx` → desktop_office read
- 避免 planner 误选 shell 检查、文件不创建。

## 实测
```text
用 Word 在 tmp/app_sa_word.docx 写入 APP_SA_WORD_OK：
  8256ms，kind=app_action，status=done
  verified=true，read_back=APP_SA_WORD_OK
  文件真实存在 14452 bytes
```

## 说明
```text
只改 SA 专属链路；普通模式未动。
Word COM 冷启动约 8s。
```