# -*- coding: utf-8 -*-
"""DeepSeek 网页对话版后端：通过 WorkBuddy browser-mcp 驱动**已登录**的 Edge。

为什么不用 cookie 文件
----------------------
Edge 运行中时 `Network/Cookies` 被独占，复制会 PermissionError；而且直接读
cookie 属于凭据操作，没必要。WorkBuddy 的浏览器扩展已经挂在用户的 Default
profile 上，走它的 MCP 工具即可复用登录态。

三个必须注意的点
----------------
1. **browser_id 不能硬编码**：同一个 Edge 在 agent 会话里是 2、在独立 MCP
   连接里是 1。只能按 `type=="extension"` / `family=="edge"` / `profile` 动态找。
2. **tab 可能已存在**：用户本来就开着 chat.deepseek.com，优先复用；没有才新建。
   用完 `tabs_finalize` 释放控制，不要把用户的标签页一直锁住。
3. **DOM 快照会把消息和 UI 文案混在一起**：只能按"发送文本之后的增量"提取，
   并剥掉尾部固定文案。这是网页版固有的脆弱点，失败必须留痕并让调度层降级。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .backend_dispatch import (BackendPort, BackendResult, KIND_CHAT, COST_FREE)

DEEPSEEK_URL = "https://chat.deepseek.com/"
MCP_REL = ("~/.workbuddy/plugins/cache/workbuddy-browser-use/browser-use/1.2.1/"
           "bin/browser-mcp.exe")
UI_TAIL = ("深度思考", "智能搜索", "内容由 AI 生成", "请仔细甄别",
           "深度思考智能搜索内容由 AI 生成，请仔细甄别")
POLL_S = 1.5
DEFAULT_WAIT_S = 45.0   # 必须低于 App HTTP 客户端超时，否则线程会泄漏占住 tab


def mcp_exe() -> Path:
    return Path(os.path.expanduser(MCP_REL))


def _unwrap(raw: dict) -> dict:
    """MCPClient.call_tool 的 output 是 JSON 文本，解开 result。"""
    if not isinstance(raw, dict):
        return {}
    text = str(raw.get("output") or "")
    try:
        obj = json.loads(text)
    except Exception:  # noqa: BLE001
        return {"text": text}
    if isinstance(obj, dict) and "result" in obj:
        res = obj.get("result")
        if isinstance(res, list):
            return {"items": res}
        return res if isinstance(res, dict) else {"text": str(res or "")}
    if isinstance(obj, list):
        return {"items": obj}
    return obj if isinstance(obj, dict) else {"text": text}


class DeepSeekWebBackend(BackendPort):
    name = "deepseek_web"
    kind = KIND_CHAT
    capabilities = ("chat", "browser")
    cost = COST_FREE

    def __init__(self, wait_s: float = DEFAULT_WAIT_S, poll_s: float = POLL_S):
        self.wait_s = float(wait_s or DEFAULT_WAIT_S)
        self.poll_s = max(0.5, float(poll_s or POLL_S))

    def available(self, ctx: dict) -> tuple:
        if not mcp_exe().is_file():
            return False, "WorkBuddy browser-mcp 不存在"
        c = dict(ctx or {})
        if c.get("allow_deepseek_web") is False:
            return False, "调用方禁用网页版"
        return True, ""

    @staticmethod
    def _find_browser(client) -> tuple:
        r = _unwrap(client.call_tool("browsers_list", {}))
        rows = r.get("items") or r.get("browsers") or []
        for b in rows:
            if not isinstance(b, dict):
                continue
            if str(b.get("type") or "") == "extension" and \
                    str(b.get("family") or "") == "edge":
                return int(b.get("browser_id") or 0), "已登录 Edge 扩展"
        return 0, "没有已登录的 Edge 浏览器扩展"

    @staticmethod
    def _find_or_open_tab(client, browser_id: int) -> tuple:
        r = _unwrap(client.call_tool("user_open_tabs", {"browser_id": browser_id}))
        rows = r.get("items") or r.get("tabs") or []
        for t in rows:
            if "chat.deepseek.com" in str(t.get("url") or ""):
                return int(t.get("tab_id") or 0), False
        r2 = _unwrap(client.call_tool("tabs_new", {
            "browser_id": browser_id, "url": DEEPSEEK_URL}))
        return int(r2.get("tab_id") or 0), True

    @staticmethod
    def _extract(snapshot: str, sent: str) -> str:
        """从可见 DOM 快照里取"发送文本之后"的新增回复。"""
        # textarea 的 value 属性会写入刚发送的文本；若不过滤，会在模型还没
        # 回复时把属性片段当成答案（假成功）。消息气泡只在 div 里。
        text = chr(10).join(line for line in str(snapshot or "").splitlines()
                          if "<textarea" not in line)
        # 同一个问题可能之前问过：必须取**最后一次**，否则会把整段历史当答案。
        pos = text.rfind(sent)
        if pos < 0:
            return ""
        tail = text[pos + len(sent):]
        # 快照是 "<div node_id=N>…</div>" 多行；只取同一行到 </div>
        tail = tail.split("</div>")[0]
        for u in UI_TAIL:
            idx = tail.find(u)
            if idx > 0:
                tail = tail[:idx]
        return tail.strip(" ：:\n\r\t")

    def run(self, task: str, ctx: dict = None, emit=None) -> BackendResult:
        emit = emit or (lambda ev: None)
        sent = str(task or "").strip()
        if not sent:
            return BackendResult(False, note="任务为空")
        from .mcp_client import MCPClient
        client = MCPClient("browser", [str(mcp_exe())], timeout=60)
        browser_id = 0
        tab_id = 0
        created = False
        try:
            tools = client.start()
            if not any(str(t.get("name")) == "dom_cua_get_visible_dom" for t in tools):
                return BackendResult(False, note="browser-mcp 缺少 DOM 工具")
            browser_id, why = self._find_browser(client)
            if not browser_id:
                return BackendResult(False, note=why)
            tab_id, created = self._find_or_open_tab(client, browser_id)
            if not tab_id:
                return BackendResult(False, note="无法取得 DeepSeek 标签页")
            claimed = _unwrap(client.call_tool("tabs_claim", {
                "browser_id": browser_id, "tab_id": tab_id}))
            emit({"type": "deepseek_web", "stage": "claim",
                  "browser_id": browser_id, "tab_id": tab_id,
                  "raw": str(claimed)[:200]})

            snap = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
                "browser_id": browser_id, "tab_id": tab_id}))
            before = str(snap.get("snapshot") or "")
            node = ""
            for line in before.splitlines():
                if "textarea" in line and "search" in line:
                    import re
                    m = re.search(r'node_id=(\d+)', line)
                    if m:
                        node = m.group(1)
                        break
            if not node:
                return BackendResult(False, note="页面上找不到 DeepSeek 输入框（可能未登录或改版）")

            client.call_tool("dom_cua_click", {
                "browser_id": browser_id, "tab_id": tab_id, "node_id": node})
            client.call_tool("dom_cua_type", {
                "browser_id": browser_id, "tab_id": tab_id, "text": sent})
            client.call_tool("cua_keypress", {
                "browser_id": browser_id, "tab_id": tab_id, "keys": "Enter"})
            emit({"type": "deepseek_web", "stage": "sent", "chars": len(sent)})

            deadline = time.time() + self.wait_s
            answer = ""
            while time.time() < deadline:
                time.sleep(self.poll_s)
                cur = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
                    "browser_id": browser_id, "tab_id": tab_id}))
                answer = self._extract(str(cur.get("snapshot") or ""), sent)
                if answer:
                    break
            if not answer:
                return BackendResult(False, note="等待 %.0fs 未见回复" % self.wait_s)
            return BackendResult(True, answer=answer, progress=True,
                                 note="deepseek_web 已回复 %d 字符" % len(answer),
                                 meta={"browser_id": browser_id, "tab_id": tab_id,
                                       "created_tab": created})
        except Exception as exc:  # noqa: BLE001
            return BackendResult(False, note="%s: %s" % (type(exc).__name__, str(exc)[:200]))
        finally:
            try:
                if browser_id and tab_id:
                    client.call_tool("tabs_finalize", {
                        "browser_id": browser_id,
                        "keep": [{"tab_id": tab_id, "status": "deliverable"}]})
            except Exception:
                pass
            client.close()
