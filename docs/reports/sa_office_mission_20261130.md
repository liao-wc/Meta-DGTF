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

## 附带修复
```text
旧启发式：任何含 tmp+文件 的目标都会加 list_dir tmp；
已收紧为仅含“列/目录”时触发。
```