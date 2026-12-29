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

from dgtf_engine.sa.backend_dispatch import (BackendPort, BackendResult, KIND_CHAT, COST_FREE)

DEEPSEEK_URL = "https://chat.deepseek.com/"
MCP_REL = ("~/.workbuddy/plugins/cache/workbuddy-browser-use/browser-use/1.2.1/"
           "bin/browser-mcp.exe")
UI_TAIL = ("深度思考", "智能搜索", "内容由 AI 生成", "请仔细甄别",
           "深度思考智能搜索内容由 AI 生成，请仔细甄别")
POLL_S = 1.5
DEFAULT_WAIT_S = 45.0   # 必须低于 App HTTP 客户端超时，否则线程会泄漏占住 tab


def _mcp_version_key(p: Path) -> tuple:
    """从 1.3.2 这样的目录名提取可比较的版本元组。"""
    import re as _re
    name = str(p.parents[1].name if len(p.parents) > 1 else "")
    nums = tuple(int(x) for x in _re.findall(r"\d+", name))
    return nums or (0,)


def mcp_exe() -> Path:
    """定位 browser-mcp：显式 env > 最新安装版本 > 旧固定路径。

    ★ [SA V0.15.7] MCP_REL 钉死 1.2.1，插件已升到 1.3.x，
      旧实现让 deepseek_web / workbuddy_web 永久「不可用」。
    """
    override = str(os.getenv("DGTF_BROWSER_MCP_EXE") or "").strip()
    if override:
        p = Path(os.path.expanduser(override))
        if p.is_file():
            return p
    pinned = Path(os.path.expanduser(MCP_REL))
    root = pinned.parents[2] if len(pinned.parents) > 2 else None
    if root and root.is_dir():
        found = [p for p in root.glob("*/bin/browser-mcp.exe") if p.is_file()]
        if found:
            return max(found, key=_mcp_version_key)
    return pinned


_FLAG_PATH = Path(__file__).resolve().parents[2] / "dgtf_memory" / "deepseek_web_flags.json"


def _flags_load() -> dict:
    """读开关状态。空/损坏一律返回 {}（= 未知，首轮不点）。"""
    try:
        import json as _j
        d = _j.loads(_FLAG_PATH.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _flags_save(d: dict) -> None:
    try:
        import json as _j
        import time as _t
        d = dict(d or {})
        d["verified_at"] = round(_t.time(), 1)
        _FLAG_PATH.parent.mkdir(parents=True, exist_ok=True)
        _FLAG_PATH.write_text(_j.dumps(d, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    except Exception:
        pass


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
    quality = 1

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
        """始终新建专用标签 = 每次都是全新会话。

        复用用户标签有两个实测坑：① 历史消息把 DOM 快照撑满，回复锚点
        rfind 命中的是旧对话；② 用户正在看的标签会被滚动/finalize 干扰。
        新建标签登录态来自同一 Edge profile，天然已登录且是全新会话。
        """
        r2 = _unwrap(client.call_tool("tabs_new", {
            "browser_id": browser_id, "url": DEEPSEEK_URL}))
        return int(r2.get("tab_id") or 0), True

    @staticmethod
    def _extract(snapshot: str, sent: str, done: bool = False) -> str:
        """从可见 DOM 快照里取真正答案（跳过思考过程）。

        实机快照把"提问+已思考+思考过程+答案+UI 噪音"揉进同一个 div：
          <提问>已思考（用时 1 秒）<思考>最终只输出 X。X 深度思考...甄别
        老实现用 rfind(sent) 切，tail 是整段思考 → 假成功。改为：先在消息气泡
        内定位"已思考"，取其后文本；思考过程里出现"最终/答案/输出"等引导句时，
        答案通常紧跟其后（可能重复一次），取最后一段有效文本。
        """
        # textarea 的 value 属性含刚发送的文本；不过滤会在模型没回复时假成功。
        lines = [ln for ln in str(snapshot or "").splitlines()
                 if "<textarea" not in ln]
        # ★ 按 </div> 切块（实机一行一 div，判据快照可能一行多 div）。
        #   完整回复气泡块必带 footer「内容由 AI 生成」；侧边栏标题块没有。
        #   取最后一个这样的块 = 本轮回复，别把历史/标题当答案。
        blocks = []
        for ln in lines:
            blocks.extend(ln.split("</div>"))
        # 优先含 footer 的块（完整回复）；否则含 sent 的块（截断回复也能定位）。
        # 不要 fallback 到 blocks 的末块——无 footer 时常是空串/无关节点。
        cand = [b for b in blocks if "内容由 AI 生成" in b]
        if not cand:
            cand = [b for b in blocks if sent in b]
        if not cand:
            return ""
        block = cand[-1]
        # ★ 块内 sent 用**第一次**出现（提问在块首）。rfind 会落进回复正文——
        #   短提问（如"你好"）是回复前缀时，rfind 切进回复中间，答案开头被吃（实机踩过）。
        pos = block.find(sent)
        if pos < 0:
            return ""
        tail = block[pos + len(sent):]
        # 剥 UI 噪音（尾部固定文案）
        for u in UI_TAIL:
            idx = tail.find(u)
            if idx > 0:
                tail = tail[:idx]
        # ★ 无条件从整段找"最终/输出/答案/结论"引导句后紧跟的答案。
        #   不依赖"已思考"——实机提问文本被 DOM 改写时，rfind(sent) 后的
        #   tail 里没有"已思考"，旧实现整段思考被当答案（假成功）。
        #   无引导句 = 还在思考中途，返回空让轮询继续等。
        import re as _re
        body = tail.split("已思考", 1)[1] if "已思考" in tail else tail
        cands = []
        for m in _re.finditer(
                r"(?:最终(?:只)?输出|最终(?:只)?答案|最终(?:只)?|只?输出|答案是|所以答案是|因此|结论)[:：。\s]*((?:[^\n。]|。(?=[0-9A-Za-z]))+)",
                body):
            seg = m.group(1).strip(" ：:\n\r\t。")
            if seg:
                cands.append(seg)
        if cands:
            # 最后一段引导句后的答案；按句号切取末段（答案常在末尾重复一次）
            tail = cands[-1]
            parts = [x.strip() for x in _re.split(r"[。\n]", tail) if x.strip()]
            tail = parts[-1] if parts else tail
        elif done and "已思考" in tail:
            # ★ 生成完成、无引导句的正常对话（如"你好"）：取思考段之后的末段。
            #   没有这个兜底，正常回复永远提取不到 ⇒ 全部假超时（实机踩过）。
            parts = [x.strip() for x in _re.split(r"[。\n]", body) if x.strip()]
            if not parts:
                return ""
            tail = parts[-1]
        elif not done and "已思考" in tail:
            return ""          # 还在思考中途：继续等
        # 去掉重复："X。X" / "X X" 只留一份
        tail = tail.strip(" ：:\n\r\t。")
        m = _re.match(r"^(.{1,200}?)(?:。\1|\s+\1)$", tail)
        if m:
            tail = m.group(1)
        return tail[:2000]

    def run(self, task: str, ctx: dict = None, emit=None) -> BackendResult:
        emit = emit or (lambda ev: None)
        sent = str(task or "").strip()
        if not sent:
            return BackendResult(False, note="任务为空")
        from dgtf_engine.sa.mcp_client import MCPClient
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
            # ★ 新建标签要等页面加载出输入框；复用标签则不需要。
            if created:
                time.sleep(3.0)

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

            # ★★ 思考/联网开关：点击是 toggle 而非单向开启——盲点会把原本开着的关掉
            #   （实测「9.11 和 9.8 哪个大」因此答错）。改为**结果驱动**：
            # ★★ 实测（2026-11-17 三次复现）：这两个开关**默认都是开的、且可同时开**，
            #   点击是 **toggle** —— 盲点只会把开着的关掉（「9.11 vs 9.8」因此答成 9.11 大）。
            #   所以默认**绝不点**，只在明确记录为「关」时才点一次。
            #   深度思考有硬标志（回复里的「已思考（用时 N 秒）」）可验证；
            #   智能搜索没有可靠标志，一律信用户默认，不主动改它。
            _flags = _flags_load()
            if _flags.get("deep_think") is False:
                try:
                    _snap2 = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
                        "browser_id": browser_id, "tab_id": tab_id}))
                    _txt2 = str(_snap2.get("snapshot") or "")
                    _nid = ""
                    for _line in _txt2.splitlines():
                        if "深度思考" in _line:
                            import re as _re
                            _m = _re.search(r'node_id=(\d+)', _line)
                            if _m:
                                _nid = _m.group(1)
                                break
                    if _nid:
                        client.call_tool("dom_cua_click", {
                            "browser_id": browser_id, "tab_id": tab_id,
                            "node_id": _nid})
                        emit({"type": "deepseek_web", "stage": "flag_on",
                              "flag": "deep_think"})
                        time.sleep(1.4)
                except Exception:
                    pass

            # ★ 点开关会让页面重渲染，之前抓到的输入框 node_id 会 stale
            #   （实测第二轮因此 61s 等空）。这里**重新取快照**再定位输入框。
            try:
                _snap3 = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
                    "browser_id": browser_id, "tab_id": tab_id}))
                _txt3 = str(_snap3.get("snapshot") or "")
                import re as _re3
                for _line in _txt3.splitlines():
                    if "textarea" in _line and "search" in _line:
                        _m3 = _re3.search(r'node_id=(\d+)', _line)
                        if _m3:
                            node = _m3.group(1)
                            break
            except Exception:
                pass

            client.call_tool("dom_cua_click", {
                "browser_id": browser_id, "tab_id": tab_id, "node_id": node})
            client.call_tool("dom_cua_type", {
                "browser_id": browser_id, "tab_id": tab_id, "text": sent})
            client.call_tool("cua_keypress", {
                "browser_id": browser_id, "tab_id": tab_id, "keys": "Enter"})
            emit({"type": "deepseek_web", "stage": "sent", "chars": len(sent)})
            _flags0 = _flags_load()

            deadline = time.time() + self.wait_s
            answer = ""
            last = ""
            stable = 0
            while time.time() < deadline:
                time.sleep(self.poll_s)
                # ★ 实机根因：回复区在可视区外时，可见 DOM 快照里没有回复正文，
                #   只有侧边栏被改写的标题（"只回复FINAL_OK"），锚点对不上 ⇒ 等空
                #   到 45s 超时。轻滚一下让对话区进入可见 DOM（wb 后端已验证有效）。
                client.call_tool("cua_scroll", {"browser_id": browser_id,
                                                "tab_id": tab_id, "x": 900, "y": 400,
                                                "scroll_x": 0, "scroll_y": -400})
                cur = _unwrap(client.call_tool("dom_cua_get_visible_dom", {
                    "browser_id": browser_id, "tab_id": tab_id}))
                snap_cur = str(cur.get("snapshot") or "")
                cand = self._extract(snap_cur, sent, done=True)
                # ★ 完成信号：答案连续 4 次相同（约 6s，挡思考停顿）。
                #   footer 门控对长思考回复失效（footer 被截断读不到），已弃用。
                if cand and cand == last:
                    stable += 1
                else:
                    stable = 0
                last = cand
                if cand and stable >= 4:
                    answer = cand
                    break
            if not answer:
                return BackendResult(False, note="等待 %.0fs 未见回复" % self.wait_s)
            # ★ 结果驱动：回复里「已思考（用时 N 秒）」是深度思考**确实生效**的硬标志
            #   （_extract 会把它当 UI 噪声剔除，所以这里用原始快照判定）。
            #   联网同理：出现来源卡片/引用标记说明智能搜索生效。
            try:
                _raw = snap_cur if isinstance(snap_cur, str) else ""
                if "已思考" in _raw or "思考中" in _raw:
                    _flags0["deep_think"] = True
                elif _flags0.get("deep_think") is None:
                    _flags0["deep_think"] = False
                # 智能搜索**没有可靠标志**（回复里不一定出现"来源/网页"字样），
                # 只在确实看到搜索痕迹时记 True，否则保持原值（未知≠关）。
                if any(_k in _raw for _k in ("搜索结果", "已阅读", "来源网站")):
                    _flags0["smart_search"] = True
                _flags_save(_flags0)
                emit({"type": "deepseek_web", "stage": "flags_verified",
                      "deep_think": _flags0.get("deep_think"),
                      "smart_search": _flags0.get("smart_search")})
            except Exception:
                pass
            _dt = _flags0.get("deep_think")
            return BackendResult(True, answer=answer, progress=True,
                                 note=("deepseek_web 已回复 %d 字符 · 思考%s"
                                       % (len(answer),
                                          "开" if _dt is True else
                                          ("关" if _dt is False else "未知"))),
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
