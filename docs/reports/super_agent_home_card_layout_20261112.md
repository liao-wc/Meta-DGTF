# 首屏 Super Agent 卡片布局修复

时间：2026-11-12 18:45 CST

## 问题

首屏卡片未跟随 `--home-shift` 位移，和输入框重叠。

## 修复

- `body.stage-empty #home-sa-card` 使用 `top:var(--home-shift,0px)`；
- 与欢迎语、输入框使用同一套首屏居中位移；
- 卡片与输入框恢复 14px 间距。

## 实测

    卡片   top=180 bottom=280
    输入框 top=294 bottom=392
    overlap = false
    body = stage-empty

截图：docs/ui_home_super_agent_20261112.png

## 门禁

app_version_check：PASS
app_full_check：PASS
file_integrity_check：bad=0