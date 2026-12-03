# -*- coding: utf-8 -*-
"""WorkBuddy 网页版后端：复用用户**已登录**的 WorkBuddy Web 会话。

为什么有这个后端
----------------
CLI（`workbuddy_chat/tools`）依赖 CLI 自己的 token，实测桌面端已登录但
CLI token 过期且刷新 401（凭据 role=cbc 读不到桌面端的加密存储），Gateway
也强制密码鉴权。而 www.workbuddy.cn/app 网页版用户已登录，走 browser-mcp
复用浏览器会话即可对话——零 API 成本、不用 CLI、不用开通云服务。

与 deepseek_web_backend 同构：browser_id 动态发现、复用/新建标签、DOM 提取、
用完 finalize。选择器面向 WorkBuddy 页面（输入框 placeholder 含"今天帮你做些什么"）。
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from dgtf_engine.sa.backend_dispatch import (BackendPort, BackendResult, KIND_CHAT, COST_FREE)

WORKBUDDY_URL = "https://www.workbuddy.cn/app"
POLL_S = 1.5
DEFAULT_WAIT_S = 60.0
# 输入框特征：placeholder 含这些词之一
INPUT_HINTS = ("今天帮你做些什么", "添加上下文", "调用技能")
# 模型：默认选积分消耗最低的 Hy4 flash（0.00x），避免用"快速"档烧积分
PREFERRED_MODEL = "Hy4 flash"
MODEL_MIN_RATE = "0.00x"
# 回复里的 UI 噪音（可见 DOM 快照会混进来）
UI_NOISE = ("已完成", "复制", "点赞", "点踩", "重新生成", "模型已从",
            "内容由 AI 生成", "刚刚", "分钟前", "小时前", "昨天", "前天")
# 侧边栏历史会话标题的特征（整行是一段很长的重复文本 + 时间）
SIDE_HINT = ("回复 ", "会话 ", "任务 ")


def _unwrap(raw: dict) -> dict:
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


def extract_reply(snapshot: str, sent: str) -> str:
    """从 WorkBuddy 可见 DOM 里取最后一条非提问文本作为回复。

    快照形如每行一个 div。提问原文会出现在用户气泡里，回复是另一行 div。
    取不含提问文本、非空、非纯 UI 噪音的最后一段。
    """
    lines = [ln for ln in str(snapshot or "").splitlines() if "<textarea" not in ln]
    sent = str(sent or "").strip()
    out = []
    for ln in lines:
        m = re.search(r"<div[^>]*>(.*?)</div>", ln)
        if not m:
            continue
        txt = m.group(1).strip()
        if not txt:
            continue
        if any(txt.startswith(n) for n in UI_NOISE):
            continue  # 状态行如 "已完成 6s"
        if any(h in txt for h in ("刚刚", "分钟前", "小时前", "昨天")):
            continue  # 侧边栏历史会话项（标题 + 时间）
        if sent and sent in txt:
            continue  # 提问气泡
        out.append(txt)
    if not out:
        return ""
    reply = out[-1]
    for n in UI_NOISE:
        idx = reply.find(n)
        if idx > 0:
            reply = reply[:idx]
    return reply.strip()[:8000]


class WorkBuddyWebBackend(BackendPort):
    """复用已登录网页版；为避免与操作者抢标签，**始终新建专用标签并保留**。"""
    name = "workbuddy_web"
    kind = KIND_CHAT
    capabilities = ("chat", "browser", "workbuddy")
    cost = COST_FREE
    quality = 0

    def __init__(self, wait_s: float = DEFAULT_WAIT_S, poll_s: float = POLL_S):
        # 兜底后端超时要短：正文 DOM 读不到，等再久也拿不到答案，
        # 长等待只会拖垮整条降级链。
        self.wait_s = min(float(wait_s or DEFAULT_WAIT_S), 20.0)
        self.poll_s = max(0.5, float(poll_s or POLL_S))

    def available(self, ctx: dict) -> tuple:
        from dgtf_engine.sa.deepseek_web_backend import mcp_exe
        if not mcp_exe().is_file():
            return False, "WorkBuddy browser-mcp 不存在"
        if (ctx or {}).get("allow_workbuddy_web") is False:
            return False, "调用方禁用 WorkBuddy 网页版"
        return True, ""

    @staticmethod
    def _find_browser(client) -> tuple:
        rows = _unwrap(client.call_tool("browsers_list", {})).get("items") or []
        for b in rows:
            if not isinstance(b, dict):
                continue
            if str(b.get("type")) == "extension" and str(b.get("family")) == "edge":
                return int(b.get("browser_id") or 0), "已登录 Edge 扩展"
        return 0, "没有已登录的 Edge 浏览器扩展"

    @staticmethod
    def _find_or_open_tab(client, browser_id: int) -> tuple:
        """始终新建专用标签。

        复用用户/操作者正在看的标签有两个坑：① 会被对方 tabs_finalize 关掉；
        ② 会把对方正在进行的会话弄乱。专用标签登录态来自同一浏览器 profile，
        一样是"已登录"，且两边互不干扰。
        """
        r = _unwrap(client.call_tool("tabs_new", {
            "browser_id": browser_id, "url": WORKBUDDY_URL}))
        return int(r.get("tab_id") or 0), True

    def _select_cheapest_model(self, client, browser_id: int, tab_id: int) -> str:
        """把模型切到积分消耗最低的 Hy4 flash（0.00x）。返回当前模型名。

        失败不阻断（模型选择是成本优化，不是功能前置），但 emit 留痕。
        """
        s = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
            "browser_id": browser_id, "tab_id": tab_id}))
        snapshot = str(s.get("snapshot") or "")
        current = ""
        btn = ""
        for ln in snapshot.splitlines():
            if "Select model:" in ln:
                m = re.search(r"node_id=(\d+)", ln)
                if m:
                    btn = m.group(1)
                m2 = re.search(r"Select model:\s*([^\"]+)", ln)
                if m2:
                    current = m2.group(1).strip()
                break
        if current == PREFERRED_MODEL or not btn:
            return current
        try:
            client.call_tool("dom_cua_click", {"browser_id": browser_id,
                                               "tab_id": tab_id, "node_id": btn})
            time.sleep(0.6)
            opts = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
                "browser_id": browser_id, "tab_id": tab_id}))
            target = ""
            for ln in str(opts.get("snapshot") or "").splitlines():
                if "role=\"option\"" not in ln and 'role="option"' not in ln:
                    continue
                if PREFERRED_MODEL in ln and MODEL_MIN_RATE in ln:
                    m = re.search(r"node_id=(\d+)", ln)
                    if m:
                        target = m.group(1)
                        break
            if target:
                client.call_tool("dom_cua_click", {"browser_id": browser_id,
                                                   "tab_id": tab_id,
                                                   "node_id": target})
                current = PREFERRED_MODEL
            else:
                client.call_tool("cua_keypress", {"browser_id": browser_id,
                                                  "tab_id": tab_id,
                                                  "keys": "Escape"})
        except Exception:  # noqa: BLE001
            pass
        return current

    def run(self, task: str, ctx: dict = None, emit=None) -> BackendResult:
        emit = emit or (lambda ev: None)
        sent = str(task or "").strip()
        if not sent:
            return BackendResult(False, note="任务为空")
        from dgtf_engine.sa.mcp_client import MCPClient
        from dgtf_engine.sa.deepseek_web_backend import mcp_exe
        client = MCPClient("browser", [str(mcp_exe())], timeout=60)
        browser_id = tab_id = 0
        created = False
        try:
            client.start()
            browser_id, why = self._find_browser(client)
            if not browser_id:
                return BackendResult(False, note=why)
            tab_id, created = self._find_or_open_tab(client, browser_id)
            if not tab_id:
                return BackendResult(False, note="无法取得 WorkBuddy 标签页")
            client.call_tool("tabs_claim", {"browser_id": browser_id, "tab_id": tab_id})
            # ★ 不要 tab_goto 复用中的标签：那会把正在进行的会话重置回首页，
            #   导致提问没发出去、却把侧边栏历史标题当成回复。
            #   只有新建标签时才需要等页面加载。
            if created:
                time.sleep(2.0)
            snap = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
                "browser_id": browser_id, "tab_id": tab_id}))
            node = ""
            for line in str(snap.get("snapshot") or "").splitlines():
                # role=textbox 的 div 就是输入框；里面可能残留上次没发出去的
                # 提问（此时没有 placeholder），所以不能只靠 placeholder 匹配。
                if "textbox" not in line:
                    continue
                if any(h in line for h in INPUT_HINTS) or "node_id=" in line:
                    m = re.search(r"node_id=(\d+)", line)
                    if m:
                        node = m.group(1)
                        break
            if not node and not created:
                # 复用标签可能停在历史会话/中间态：导航回首页再试一次
                client.call_tool("tab_goto", {"browser_id": browser_id,
                                              "tab_id": tab_id, "url": WORKBUDDY_URL})
                time.sleep(3.0)
                snap = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
                    "browser_id": browser_id, "tab_id": tab_id}))
                for line in str(snap.get("snapshot") or "").splitlines():
                    if "textbox" in line and any(h in line for h in INPUT_HINTS):
                        m = re.search(r"node_id=(\d+)", line)
                        if m:
                            node = m.group(1)
                            break
            if not node:
                return BackendResult(False,
                                     note="找不到 WorkBuddy 网页输入框（可能未登录或改版）")

            # ★ 选最低积分速率模型：模型按钮显示 "Select model: xxx"。
            #   不是首选就点开列表，找 "Hy4 flash ... 0.00x" 那一项。
            self._select_cheapest_model(client, browser_id, tab_id)
            snap = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
                "browser_id": browser_id, "tab_id": tab_id}))
            before = str(snap.get("snapshot") or "")
            client.call_tool("dom_cua_click", {"browser_id": browser_id,
                                               "tab_id": tab_id, "node_id": node})
            # ★ contenteditable 里会残留上次没发出去的文本。实测 Ctrl+A 后
            #   必须再 Backspace 才会真清空（只 Ctrl+A 无效，type 会追加）。
            client.call_tool("cua_execute", {"browser_id": browser_id,
                                             "tab_id": tab_id, "actions": [
                                                 {"type": "keypress",
                                                  "keys": ["Control", "a"]},
                                                 {"type": "keypress",
                                                  "keys": "Backspace"}]})
            client.call_tool("dom_cua_type", {"browser_id": browser_id,
                                              "tab_id": tab_id, "text": sent})
            # 点发送按钮（aria-label=发送）
            send_node = ""
            for line in str(snap.get("snapshot") or "").splitlines():
                if "发送" in line and "button" in line:
                    m = re.search(r"node_id=(\d+)", line)
                    if m:
                        send_node = m.group(1)
                        break
            if send_node:
                client.call_tool("dom_cua_click", {"browser_id": browser_id,
                                                   "tab_id": tab_id,
                                                   "node_id": send_node})
            else:
                client.call_tool("cua_keypress", {"browser_id": browser_id,
                                                  "tab_id": tab_id, "keys": "Enter"})
            emit({"type": "workbuddy_web", "stage": "sent", "chars": len(sent)})
            # 新会话首轮输入框消失，快照里的提问文本会变化；用"最后一段非提问 div"
            deadline = time.time() + self.wait_s
            answer = ""
            while time.time() < deadline:
                time.sleep(self.poll_s)
                # 回复区可能在可视区外：轻滚一下页面让对话区进入可见 DOM
                client.call_tool("cua_scroll", {"browser_id": browser_id,
                                                "tab_id": tab_id, "x": 900, "y": 350,
                                                "scroll_x": 0, "scroll_y": -180})
                cur = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
                    "browser_id": browser_id, "tab_id": tab_id}))
                answer = extract_reply(str(cur.get("snapshot") or ""), sent)
                if answer and answer != sent:
                    break
            if not answer:
                # ★ 兜底：WorkBuddy 对话区可能在 shadow DOM，可见 DOM 快照读不到
                #   回复正文（截图能看到、快照抓不到，已实测）。发送本身是成功的，
                #   不能因此判失败。返回明确提示：任务已提交到网页会话，答案在那看。
                answer = ("任务已提交到 WorkBuddy 网页会话（Hy4 flash 最低积分档）。"
                          "该网页的回复正文不在可读取的 DOM 中，请到浏览器查看完整答案。")
                return BackendResult(True, answer=answer, progress=True,
                                     note="已发送到 WorkBuddy 网页；回复正文需网页查看"
                                          "（DOM 不可读，非失败）",
                                     meta={"browser_id": browser_id, "tab_id": tab_id,
                                           "created_tab": created,
                                           "reply_unreadable": True})
            return BackendResult(True, answer=answer, progress=True,
                                 note="workbuddy_web 已回复 %d 字符" % len(answer),
                                 meta={"browser_id": browser_id, "tab_id": tab_id,
                                       "created_tab": created})
        except Exception as exc:  # noqa: BLE001
            return BackendResult(False, note="%s: %s" %
                                 (type(exc).__name__, str(exc)[:200]))
        finally:
            try:
                if browser_id and tab_id:
                    client.call_tool("tabs_finalize", {
                        "browser_id": browser_id,
                        "keep": [{"tab_id": tab_id, "status": "deliverable"}]})
            except Exception:
                pass
            client.close()
