# Meta-DGTF App V2.16.171

## 改进（SA 专属链路）

- SA unified 入口增加 Excel 写/读进程内快路径：
  `用 Excel 在 x.xlsx 写入 A1=...` → desktop_office write
  `用 Excel 读取 x.xlsx 的 A1` → desktop_office read
  写入必须回读 verified 才成功。
- self_kernel 动作排除规则扩展：
  任意动作词且非问句/状态，不再抢答 Excel/文件/窗口/浏览器操作。

## 实测
```text
Excel 写入 A1=APP_SA_OFFICE_OK：
  6719ms，verified=true，read_back=APP_SA_OFFICE_OK
Excel 读取 A1：
  成功，value=APP_SA_OFFICE_OK
文件真实存在 8758 bytes
```

## 说明
```text
只改 SA 专属 unified 入口与 self_kernel；普通模式未动。
```