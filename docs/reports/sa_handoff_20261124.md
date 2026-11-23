# SA 交接说明 2026-11-24

## App
- 版本：2.16.120
- 启动：pythonw dgtf_app/server.py --port 8765
- 访问 token：dgtf_memory/.access_token
- 取访问链接：python scripts/show_access_url.ps1
- 健康：/api/health
- 完整检查：python scripts/app_full_check.py
- FastGate：python fast_gate.py

## 关键门禁
- APP 完整检查：65 项
- FastGate：41 项
- App selftest：582/0
- 冷启动预算：≤10s
- 静态资源预算：app.js ≤1.4MB
- 20 分钟 soak：40/0
- 30 分钟 soak：进行中

## 外部工具
- ffmpeg 9.1 / ffprobe：视频与元数据
- jq 1.8.2：JSON 处理
- Day03 v2：1080x1920 / 29.05s

## 在线
- Agent daemon：pid 4564
- watchdog：online
- DSH RPC：ok
- SA MCP：23 tools
- Browser MCP：ok

## 真实短板
- answer_ready_rate：13.1%
- 缺证伪条件：31
- 缺整合后的回答：20
- 缺残余风险：14
- fullchain all_closure：__BUDGET_STOP__

## 抖音
- 作品 2
- 两条均 0 播放
- 不删、不改、不重复发
- Day03 v2：计划 2026-11-25 20:30

## 余额
- 4.79 元

## 停止
- 09:00 或余额不足
