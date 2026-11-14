# App V2.11.234 发布说明

日期：2026-11-15
主题：人工确认面板可见性修复

## 修复

- “待人工确认”区域移到 CADF 盲评之前；
- 修复原位置被面板固定高度/滚动区域裁剪，is_displayed=false 的问题；
- 现在 6 项确认项与 0/6 统计在 App 面板首屏可见。

## 验证

- Selenium：panel displayed=true，rect 1368x468；
- 6 个标签文本全部存在；
- 截图 outputs/human_confirm_panel2.png。

版本号 2.11.233 → 2.11.234。
