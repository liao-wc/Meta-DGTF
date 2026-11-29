# 后台/前台路径统计（Round 73，2026-11-29）

## 采集
```text
每次 playbook_preflight 增加 path 字段：
  background：UIA / context / process / shell / Office / 文件 / 浏览器 DOM
  foreground：capture / OCR / 坐标点击 / 键盘输入 / 浏览器截图
```

## 统计口径
```text
历史老记录没有 path，不强行归类；
background_rate = background / (background + foreground)，
path_classified 单独给出，避免分母污染。
```

## 当前读数
```text
preflight_total：306
background：3
foreground：0
path_classified：3
background_rate：1.0

top_rules：keyboard_hotkey / desktop_run / window_list / file_write / context …
```

## 意义
```text
能直接观察 SA 是走后台还是前台；
后续若 foreground_rate 升高，说明在退化为截屏路径，需要校正。
```