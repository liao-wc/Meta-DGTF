# App V2.16.27（2026-11-23）

## SA 学习本机电脑
- 新增 host_profile.py：只读盘点 OS/CPU/内存/显卡/磁盘/屏幕/网络/浏览器/开发环境/已安装软件/启动项/DGTF 路径。
- 档案持久化到 dgtf_memory/self/host_profile.json；不采集凭据。
- 新增「本机电脑资产盘点」技能，经两次成功扫描验证后 active。
- 自指问答支持：本机/电脑配置/显卡/内存/磁盘/软件/浏览器。
- API：GET /api/self/host；POST /api/self/host/refresh。
- 自我面板显示本机摘要与扫描次数。

## 实机
- Windows 11 / HONOR FRD-WX9 / i7-10750H 6C12T / 34.23GB。
- GTX 1660 Ti；C/D/E 三盘；Edge+Firefox；Python 3.13.15；139 个已安装软件。