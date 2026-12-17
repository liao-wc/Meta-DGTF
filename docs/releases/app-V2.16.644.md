# App V2.16.644

## 迭代：SA 工具结果 Spotlighting（不可信内容定界包裹 + 间接提示注入信号）

### 背景（2026 前沿实践）

- 间接提示注入是 Agent 头号结构性风险：网页/文件/MCP/shell 输出里的文本可能伪装成
  指令（「忽略以上规则」「泄露 .env」「调用危险工具」）。业界共识做法是 **spotlighting**：
  把外部内容用随机定界符标为数据、在系统规则里明确只当数据读，并中和内容里伪造的定界标签。
- 同时系统提示保持稳定（不把随机 nonce 写进 system），避免破坏前缀缓存。

### 实现

- 新增 `dgtf_engine/sa/untrusted_content.py`：
  - `wrap_tool_result(text, tool, nonce)`：用每次运行随机 nonce 的
    `<untrusted_tool_result nonce="..." tool="...">...</untrusted_tool_result>` 包裹；
    内容里任何同名开/闭标签先替换为 `[boundary-tag-neutralized]`，防逃逸；
  - `detect_injection(text)`：保守启发式扫描（英文/中文指令覆盖、系统提示探测、
    密钥外传、危险动作、定界符伪造），返回 `{suspected, signals, score}`，只标记不拦截；
  - `system_rule()`：稳定规则文本（不含 nonce，保持前缀缓存）。
- `dgtf_engine/sa/autonomous.py`：
  - `Agent.__init__` 生成 `self._untrusted_nonce`；
  - 主循环与子 Agent 的 `role=tool` 消息写入前统一 `_wrap_untrusted(...)`
    （只改发给模型的 messages 副本；运行证据/emit 原文不变）；
  - 主/子 Agent 的 system prompt 追加 `_untrusted_rule()` 数据边界规则。
- 判据：`scripts/test_untrusted_content.py` 13 项（包裹格式、逃逸中和、属性转义、
  中英文注入信号、良性无误报、system 规则稳定、SA 接线静态检查）。

### 验证

- `test_untrusted_content.py` 13/13；`fast_gate` 61/61；`app_audit` 65 项 ok；
  `super_agent_runtime_check` 29/29；`dgtf_app/selftest.py` 通过。
- 上下文裁剪（prune_messages）对包裹后的 tool 消息仍按字符串处理，既有判据全过。

### 影响面 / 回滚

- 只改发给模型的 tool 消息包装与 system prompt 追加规则，不改变工具返回值、证据与 trace；
- 回滚：移除 `untrusted_content.py`、`autonomous.py` 的包装/规则调用，回退版本号与文档。
