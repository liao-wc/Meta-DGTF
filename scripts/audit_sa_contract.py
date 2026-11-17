# -*- coding: utf-8 -*-
"""Super Agent 前后端契约审计（正向 + 反向）。

正向：前端传了 → 后端读不到？（数据丢在入口）
反向：后端返回了 → 前端没读？（功能做了但没接 UI）

背景
----
2.11.342 的 bug（run.session_id 恒为 "current"）不是孤例：两侧各自看起来都对，
字段名对不上 ⇒ 数据静默丢失、无报错。这类问题只能靠对照两侧字段集发现。

取舍
----
宁可误报不可漏报。路由块内所有 .get("k") / "k": 都算"读过/返回过"。
已知的脚本能力边界（跨函数追踪不到、正则窗口跨界）登记在 WHITELIST 里，
**必须注明原因** —— 不登记就会天天报假警，最后没人看。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_JS = ROOT / "dgtf_app" / "static" / "app.js"
SERVER = ROOT / "dgtf_app" / "server.py"

# 人工核实为「脚本追踪不到」而非 bug 的组合，格式 (url, key)
WHITELIST = {
    # action 属于相邻的 /api/sa/sessions/meta 调用，正则窗口跨界误抓
    ("/api/sa/sessions", "action"),
    # 真正的 .get("items") 在 _human_conf_save 内部（跨函数），路由块内扫不到
    ("/api/super_agent/human_confirmations", "items"),
    # run.arch 在 startUnifiedSaHome 的 _render 里读（跨函数），状态路由窗口扫不到
    ("/api/super_agent/unified/run", "arch"),
}

ROUTE = re.compile(r'if p == ["\'](/api/(?:sa|super_agent)/[^"\']+)["\']')
GETKEY = re.compile(r'\.get\(\s*["\']([A-Za-z_][A-Za-z0-9_]*)["\']')
JSONKEY = re.compile(r"[\"']([A-Za-z_][A-Za-z0-9_]*)[\"']\s*:")
NOISE = {
    "ok", "error", "items", "total", "has_more", "ts", "id", "kind",
    "status", "mode", "task", "final", "title", "n", "preview", "data",
}


def blocks(text):
    """把 server.py 按 SA 路由切成块：url -> 该路由作用域的文本"""
    lines = text.split("\n")
    out, cur, buf = {}, None, []
    for ln in lines:
        m = ROUTE.search(ln)
        if m:
            if cur:
                out[cur] = out.get(cur, "") + "\n".join(buf)
            cur = m.group(1).split("?")[0]
            buf = [ln]
            continue
        if cur and re.search(r'if p == ["\']/api/', ln):
            out[cur] = out.get(cur, "") + "\n".join(buf)
            cur, buf = None, []
            continue
        if cur:
            buf.append(ln)
    if cur:
        out[cur] = out.get(cur, "") + "\n".join(buf)
    return out


def js_requests(text):
    """前端：url -> {method, keys}"""
    out = {}
    for m in re.finditer(r'api\(\s*["\'](/api/(?:sa|super_agent)/[^"\']+)["\']', text):
        url = m.group(1).split("?")[0]
        tail = text[m.end(): m.end() + 600]
        nx = tail.find("api(")
        if nx > 0:
            tail = tail[:nx]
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
            keys = {x.group(1) for x in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)\s*:", buf)}
        rec = out.setdefault(url, {"method": "GET", "keys": set()})
        rec["keys"] |= keys
        if method == "POST":
            rec["method"] = "POST"
    return out


def js_field_reads(text):
    """前端：url -> 从返回对象上读过的属性名"""
    out = {}
    for m in re.finditer(r'api\(\s*["\'](/api/(?:sa|super_agent)/[^"\']+)["\']', text):
        url = m.group(1).split("?")[0]
        seg = text[m.end(): m.end() + 2000]
        out.setdefault(url, set()).update(
            re.findall(r"\.([A-Za-z_][A-Za-z0-9_]*)\b", seg))
    return out


def main() -> int:
    js = APP_JS.read_text(encoding="utf-8", errors="replace")
    py = SERVER.read_text(encoding="utf-8", errors="replace")
    reqs = js_requests(js)
    blks = blocks(py)
    reads = js_field_reads(js)

    print("=" * 78)
    print("Super Agent 前后端契约审计")
    print("=" * 78)
    print("前端调用 %d · 后端路由块 %d\n" % (len(reqs), len(blks)))

    high = []
    for url, rec in sorted(reqs.items()):
        if rec["method"] != "POST":
            continue
        if url not in blks:
            high.append((url, "前端 POST 但后端无此路由", []))
            continue
        read_keys = set(GETKEY.findall(blks[url]))
        ignored = sorted(k for k in rec["keys"]
                         if k not in read_keys and (url, k) not in WHITELIST)
        if ignored:
            high.append((url, "前端传了但后端读不到", ignored))

    print("── 正向：前端传 → 后端读不到 ──")
    if high:
        for url, why, keys in high:
            print("  %-44s %s" % (url, why))
            if keys:
                print("      字段: %s" % ", ".join(keys))
    else:
        print("  无")

    print("\n── 反向：后端返回 → 前端未读（可能功能没接 UI）──")
    rev = 0
    for url, blk in sorted(blks.items()):
        ret_keys = set(JSONKEY.findall(blk)) - NOISE
        unused = sorted(k for k in ret_keys if k not in reads)
        unused = [k for k in unused if (url, k) not in WHITELIST]
        if unused:
            rev += 1
            print("  %-44s %s" % (url, ", ".join(unused[:8])))
    if not rev:
        print("  无")

    print("\n── 占位符兜底（静默丢归属）──")
    soft = 0
    for pat, desc in [
        (r'get\(\s*["\']session_id["\']\s*\)\s*or\s*["\']current["\']',
         "session_id 缺省 'current'"),
        (r'get\(\s*["\']local_session_id["\']\s*\)\s*or\s*["\']["\']',
         "local_session_id 缺省空串"),
    ]:
        if re.search(pat, py):
            print("  ⚠ " + desc)
            soft += 1
    if not soft:
        print("  无")

    return 1 if high else 0


if __name__ == "__main__":
    sys.exit(main())