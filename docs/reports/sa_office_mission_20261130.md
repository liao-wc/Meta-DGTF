# Office Mission 验收（2026-11-30）

## 新增
```text
只读动作 office_read：
  Excel/Word 读取；
  目标含“读取Excel/Word文件 <path>.xlsx/.docx”自动生成；
  加入 READ_ONLY_OPS。
```

## 实测
```text
临时 Excel A1=MISSION_OFFICE_OK
goal=读取Excel文件 tmp/mission_excel.xlsx
max_steps=1，read-only

结果：
  status=done
  step=1
  actions=[{"op":"office_read","app":"Excel","path":"tmp/mission_excel.xlsx"}]
  last_output=Office 读取：Excel tmp/mission_excel.xlsx / MISSION_OFFICE_OK
```


## Word 直读修复与验收

```text
问题：Word COM 读取偶发 all_failed
修复：office_read 优先用 python-docx/openpyxl 直读，COM 仅兜底

实测：
  goal=读取Word文件 tmp/mission_word.docx
  status=done，step=1
  actions=[{"op":"office_read","app":"Word","path":"tmp/mission_word.docx"}]
  last_output=Office 读取：Word tmp/mission_word.docx / MISSION_WORD_OK
```
## 附带修复
```text
旧启发式：任何含 tmp+文件 的目标都会加 list_dir tmp；
已收紧为仅含“列/目录”时触发。
```