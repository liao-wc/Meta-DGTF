# -*- coding: utf-8 -*-
"""追加第二十批工作记录（append-only）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / ".workbuddy" / "memory" / "2026-11-16.md"

NOTE = """

## 第二十批：调度可观测可控 + 修网页假成功（App 2.11.276）

- 配置面板加独立「调度后端」下拉（9 项），不再复用语义不同的 `dgtf-agent-backend`；主输入框透传 `backend`；结果区显示"后端：xxx"与降级链 `a✓→b✗→c✓`。静态 + 无头渲染 + HTTP 三处验收 7/7。
- ★ **假成功 bug**：`_extract` 在整份 DOM 快照上 `rfind(发送文本)`，但模型未回复时 `<textarea value="…">` 已含发送文本 → 命中属性片段，把 `disabled="false"…` 当答案"秒回"。修法：先过滤 `<textarea>` 行，只从消息 div 提取；无气泡就返回空继续轮询。判据锁死两种情形。
- ★ 新标签方案试过不成立：`tabs_new` 打开确实是干净会话（snapshot 339 字符），但发送后 35s 内 DOM 始终不渲染消息气泡，只有 textarea 的 value；已放弃该方案，保留复用标签。
- ★ 网页版边界确认：超长会话下 DOM 快照截断历史 → 回复读不到（明确失败并降级，45s）；短问答复验 2.0s 回 `SA_WEB_OK`，属会话长度问题而非提取 bug。
- 判据：SA 套件 **205/205**；UI 验收 7/7；`fast_gate` 32/0；版本账/README 数字全绿。App 重启至 2.11.276（pid 27100）。
- 用户决定**不移动** C:/E: 盘的项目相关文件（涉及 WorkBuddy 安装目录、全局配置、Edge 登录态，风险过高），维持现状。
"""


def main() -> int:
    before = P.read_bytes()
    with P.open("a", encoding="utf-8", newline="") as f:
        f.write(NOTE)
    after = P.read_bytes()
    assert len(after) > len(before) and after.startswith(before), "必须是 append-only"
    print("[ok] 追加 %d 字节" % (len(after) - len(before)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
