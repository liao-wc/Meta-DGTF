# App V2.16.66（2026-11-24）

## 抖音桌面账号运营第一步
- 新增 douyin_operator.py：通过 Win32 窗口句柄 + PrintWindow 捕获被遮挡的抖音窗口，RapidOCR 读取账号信息。
- 实测账号：抖音号 56194174820，用户688425845903，关注0/粉丝0/获赞0/作品0，已登录、空账号。
- 生成 7 天内容计划 dgtf_memory/self/douyin_plan.json；定位为 Meta-DGTF/SA 本机自主智能体实验记录。
- 新增 GET/POST /api/self/douyin（inspect/plan/click）；聊天“抖音/运营抖音”；Self 能力 douyin_operator。
- 本轮只读审计和计划，不自动发布作品。

## 边界
- 发布内容前必须先生成/审核视频、封面、文案；所有点击目标必须由 OCR 文本定位并记录。