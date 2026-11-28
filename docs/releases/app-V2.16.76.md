# App V2.16.76（2026-11-24）

## 抖音发布流程封装
- 新增 douyin_publisher：读取发布页/短信状态、导航上传页、原生文件选择、填标题/描述、选择 AI 声明、点击发布。
- state() 实测：post_page=true，sms=true（Day 02 等待本人短信验证）。
- 新增 GET /api/self/douyin_publisher 和聊天“抖音发布流程”。
- Self Kernel 增加 douyin_publisher 能力。
- 边界：不代填验证码，不绕过平台本人验证。