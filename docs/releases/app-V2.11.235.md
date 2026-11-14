# App V2.11.235 发布说明

日期：2026-11-15
主题：人工确认改为模态框，保持 CADF 可见

## 修复

- 待人工确认不再占用 CADF 上方高度；
- 改为 CADF 头部按钮 + 固定定位模态框；
- 模态框可展开/关闭，6 项确认项与 0/6 统计正常；
- CADF UI 测试增加 _cadfBlindCase 就绪等待，连续 3 次 PASS。

## 验证

- Selenium：CADF visible=true；modal display=flex；6 项文本存在；
- cadf_blind_ui_check 连续 3 次通过；自动化票回滚为 0。

版本号 2.11.234 → 2.11.235。
