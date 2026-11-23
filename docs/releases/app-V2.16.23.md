# App V2.16.23（2026-11-23）

## 修复：自我模型面板入口不可见
- 自我模型区块被 SA 配置页布局逻辑误收进 display:none 的隐藏容器。
- 把 sa-self-sec 加入 SA_CONFIG_SECTION_IDS，保留在 Super Agent 配置页可见。
- 入口：左侧 Super Agent → Super Agent 配置 → 向下滚动到「自我模型」。
- 面板显示：身份/版本/能力、权限、自主循环、目标、技能、journal、预算、依赖目录、自我迭代记录。