# SA 对话系统修复：从“巡检报告”到像人回复

## 用户看到的问题

- 只说“你好”，SA 却在续写 Python 内存/sort 的技术长文，且从半句开始
- 复现时更直接：问“你好”返回的是 system_status / mission 巡检报告

## 根因（4 个）

1. **调度链误选 mission**
   backend_dispatch.plan 里 local_first 给本地后端加分，mission（本地巡检）是 HYBRID，纯对话也能进链并排到第一，于是“你好”被执行成巡检。
2. **历史根本没进对话**
   agent_console 会写 --history-file，但 autonomous_runner 没有解析它，每轮都像失忆；这也是回复会“续写上一段技术长文”的原因之一。
3. **事实问题先联网，绕过历史**
   _evidence_first_result 对任何带“？”的问题先 web_search；“我叫什么名字？”被答成网上同名文章的证据结论。
4. **没有人味层**
   纯对话提示是“统一智能助手，简洁友好”，temperature 0.2，无小话/共情/去套话处理；UI 的 instructions 也没有传给后端。

## 修复

### 新增 chat_style.py
- 语气识别：casual / emotional / technical
- 人设提示：朋友型、2-5 句短段落、不列清单、不自称 AI、不输出内部话
- 小话识别：打招呼/感谢时清空旧历史，只做短回应
- 去机器人腔：清理“作为一个AI”“希望以上回答对你有帮助”等套话
- 温度/长度自适应：0.75 / 0.8 / 0.3；700 / 800 / 1600 tokens

### 调度修复
- 纯对话排除 mission / local 后端
- 含“我/刚才/名字/记得/对话”等上下文问题排除 web 检索后端
- 事实检索跳过个人/上下文问题

### 记忆修复
- autonomous_runner 解析 history-file，转成 user/assistant 消息注入
- 更早历史摘要作为 memory 注入
- 招呼语清空历史，避免续写旧长文

### 配置打通
- UI instructions → agent_console → runner → system_extra → 提示词

## 验证

单元/回归：17 passed + 32 subtests
- test_chat_human_style.py（语气、提示、去套话、代码块保留、调度排除）
- test_dgtf_arch_chat_golden.py（32 条纯聊天 golden 不变）
- test_dgtf_arch_pipeline.py

真实 API（发布前后）：
- “你好” → “嘿，下午好。这会儿在忙什么呢，还是偷个闲？”
- “今天有点累” → 先共情，再轻轻给建议，不问户口
- “解释快速排序递归原理” → 结论+关键理由+代码，准确
- “我叫小周，记一下” → “行，小周，记住了。”
- “我叫什么名字？” → “你叫小周啊，刚跟我说过的。”
- instructions 注入 → “小周，周末想轻松点，那就别把它排成任务清单了……”

## 发布

APP 2.16.545
warnings=[]
pending=0
余额 ¥2.78

## 限制

- 只覆盖纯对话路径；工具/任务答复仍是工程口吻
- 人格仅能通过 instructions 微调，没有独立人格配置面板
- 历史保留最近 8 轮，更早只留摘要
- 真实 web 事实问题仍不读个人记忆（已通过路由规避，但非通用方案）