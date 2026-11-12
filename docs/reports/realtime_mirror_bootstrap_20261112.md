# 首屏实时镜像启动修复

时间：2026-11-12 18:36 CST

## 根因

- 首屏恢复的是静态快照，`dshCurrent.live=false`，没有启动实时轮询；
- 之前的自动启动检查使用了 `window.dshCurrent`，但 `dshCurrent` 是词法变量，检查永远为假；
- 面板打开时也没有重新启动实时镜像。

## 修复

- 实时启动最多重试 6 次，成功后停止；
- 使用词法变量检查，不再用 `window.dshCurrent`；
- 启动后保持 400ms 轮询、服务端事件缓存 0.2s；
- 面板打开不再强制重建视图；
- 所有实机验收结束用 `scripts/app_first_screen.py` 分步回首屏。

## 验证

    dc: true
    live: true
    poll: true
    events: 200+
    body: stage-run

截图：docs/ui_config_consistent_20261112.png
