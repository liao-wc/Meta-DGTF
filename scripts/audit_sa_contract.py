# -*- coding: utf-8 -*-
"""Super Agent 前后端契约审计。

背景
----
2.11.342 修的 bug 不是孤例：前端传 `local_session_id`、后端读 `session_id`，
两侧各自"看起来都对"，链路上字段名不一致 ⇒ 数据静默丢失、无任何报错。
这类问题只能靠**对照两侧字段集**发现。

设计取舍
--------
· 宁可误报，不可漏报：路由块内**所有** `.get("key")` 都算"后端读了"，
  这会带来误报（响应构造也常写 .get），但漏报的代价更高（静默丢数据）。
· URL 统一去掉查询串，避免 `/api/x?offset=` 被当成"无此路由"。
· 只审 `/api/sa/*` 与 `/api/super_agent/*`（其余链路改动风险高）。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_JS = ROOT / "dgtf_app" / "static" / "app.js"
SERVER = ROOT / "dgtf_app" / "server.py"

# 人工核实过的豁免（脚本能力边界，不是 bug）：
#   · /api/sa/sessions + action：action 属于相邻的 /api/sa/sessions/meta 调用，正则窗口跨界误抓。
#   · human_confirmations + items：后端 POST 调用 _human_conf_save(payload)，真正的
#     .get("items") 在函数内部（跨函数），路由块内扫不到。
WHITELIST = {
    ("/api/sa/sessions", "action"),
    ("/api/super_agent/human_confirmations", "items"),
}

GETKEY = re.compile(r'\.get\(\s*["\']([A-Za-z_][A-Za-z0-9_]*)["\']')


def js_requests(text):
    """前端：url -> {method, keys[:第一层 body 键]}"""
    out = {}
    for m in re.finditer(r'api\(\s*["\'](/api/(?:sa|super_agent)/[^"\']+)["\']', text):
        url = m.group(1).split("?")[0]
        tail = text[m.end(): m.end() + 1500]
        method = "POST" if re.search(r'method\s*:\s*["\']POST["\']', tail) else "GET"
        keys = set()
        bm = re.search(r'JSON\.stringify\(\s*\{', tail)
        if bm:
            seg, depth, buf, i = tail[bm.end():], 1, "", 0
            while i < len(seg) and depth > 0:
                ch = seg[i]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        break
                buf += ch
                i += 1
            keys = set(x.group(1) for x in re.finditer(r'([A-Za-z_][A-Za-z0-9_]*)\s*:', buf))
        rec = out.setdefault(url, {"method": "GET", "keys": set()})
        rec["keys"] |= keys
        if method == "POST":
            rec["method"] = "POST"
    return out


def py_handlers(text):
    """后端：url -> 该路由块内出现过的 .get("key") 键集合"""
    out, cur = {}, None
    for ln in text.split("\n"):
        m = re.search(r'if p == ["\'](/api/(?:sa|super_agent)/[^"\']+)["\']', ln)
        if m:
            cur = m.group(1).split("?")[0]
            out.setdefault(cur, set())
            continue
        if cur and re.search(r'if p == ["\']/api/', ln):
            cur = None
            continue
        if cur:
            for km in GETKEY.finditer(ln):
                out[cur].add(km.group(1))
    return out


def main() -> int:
    reqs = js_requests(APP_JS.read_text(encoding="utf-8", errors="replace"))
    handlers = py_handlers(SERVER.read_text(encoding="utf-8", errors="replace"))

    print("=" * 78)
    print("Super Agent 前后端契约审计")
    print("=" * 78)
    print("前端调用端点 %d · 后端处理器 %d\n" % (len(reqs), len(handlers)))

    high = []
    for url, rec in sorted(reqs.items()):
        if rec["method"] != "POST":
            continue
        if url not in handlers:
            high.append((url, "前端 POST 但后端无此路由", []))
            continue
        ignored = sorted(k for k in rec["keys"]
                         if k not in handlers[url] and (url, k) not in WHITELIST)
        if ignored:
            high.append((url, "前端传了但后端读不到", ignored))

    if high:
        print("── 高风险 ──")
        for url, why, keys in high:
            print("  %-46s %s" % (url, why))
            if keys:
                print("      字段: %s" % ", ".join(keys))
        print()
    else:
        print("未发现字段级不匹配。\n")

    print("── 占位符兜底（会让数据静默丢归属）──")
    py = SERVER.read_text(encoding="utf-8", errors="replace")
    hits = 0
    for pat, desc in [
        (r'get\(\s*["\']session_id["\']\s*\)\s*or\s*["\']current["\']',
         "session_id 缺省落到 'current'"),
        (r'get\(\s*["\']local_session_id["\']\s*\)\s*or\s*["\']["\']',
         "local_session_id 缺省为空串"),
    ]:
        if re.search(pat, py):
            print("  ⚠ " + desc)
            hits += 1
    if not hits:
        print("  无")

    return 1 if high else 0


if __name__ == "__main__":
    sys.exit(main())
