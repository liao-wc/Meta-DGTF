# -*- coding: utf-8 -*-
"""General web research: Bing HTML search + safe page text extraction."""
from __future__ import annotations
import base64
import hashlib
import html as _html
import json
import re
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "dgtf_memory" / "web_cache"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


def _op():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _cache_get(key):
    try:
        p = CACHE / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:20] + ".json")
        if p.is_file() and time.time() - p.stat().st_mtime < 1800:
            return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def _cache_put(key, obj):
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        p = CACHE / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:20] + ".json")
        p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _strip(s):
    s = re.sub(r"<script.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", _html.unescape(s)).strip()


def _resolve_bing(u):
    try:
        u = _html.unescape(u)
        if "bing.com/ck/a" in u:
            q = urllib.parse.urlparse(u).query
            v = urllib.parse.parse_qs(q).get("u", [""])[0]
            if v.startswith("a1"):
                raw = v[2:]
                raw += "=" * (-len(raw) % 4)
                return base64.urlsafe_b64decode(raw).decode("utf-8", "replace")
    except Exception:
        pass
    return u


def _load_env_key(name):
    try:
        p = ROOT / ".env"
        for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if ln.startswith(name + "="):
                return ln.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    import os as _os
    return str(_os.environ.get(name) or "")


def _norm_results(items):
    out = []
    for x in items or []:
        u = str(x.get("url") or x.get("link") or "")
        t = str(x.get("title") or "")
        sn = str(x.get("content") or x.get("snippet") or
                 x.get("description") or "")
        if u.startswith("http") and t:
            out.append({"title": t[:220], "url": u,
                        "snippet": sn[:600]})
    return out


def _deepseek_search(q, limit, timeout):
    key = _load_env_key("DGTF_API_KEY") or _load_env_key("DEEPSEEK_API_KEY")
    if not key:
        return None
    body = json.dumps({"query": str(q)[:128],
                       "count": max(1, min(limit, 10)),
                       "need_content": False}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/tools/search", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key,
                 "User-Agent": "dgtf-sa"})
    with _op().open(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    out = []
    for x in (d.get("results") or []):
        u = str(x.get("url") or "")
        t = str(x.get("title") or "")
        sn = str(x.get("summary") or x.get("content") or "")
        if u.startswith("http") and t:
            out.append({"title": t[:220], "url": u,
                        "snippet": sn[:600],
                        "date": str(x.get("date") or x.get("published") or "")[:40],
                        "authority": x.get("authority") or 0})
    return {"ok": bool(out), "engine": "deepseek_search", "query": q,
            "results": out}


def _tavily_search(q, limit, timeout):
    key = _load_env_key("TAVILY_API_KEY")
    if not key:
        return None
    body = json.dumps({"api_key": key, "query": q,
                       "search_depth": "advanced",
                       "max_results": max(1, min(limit, 10)),
                       "include_answer": True}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.tavily.com/search", data=body,
        headers={"Content-Type": "application/json",
                 "User-Agent": "dgtf-sa"})
    with _op().open(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    res = _norm_results(d.get("results") or [])
    return {"ok": bool(res), "engine": "tavily", "query": q,
            "results": res, "answer": str(d.get("answer") or "")[:1500]}


def _brave_search(q, limit, timeout):
    key = _load_env_key("BRAVE_API_KEY")
    if not key:
        return None
    u = ("https://api.search.brave.com/res/v1/web/search?q=" +
         urllib.parse.quote(q) + "&count=" + str(limit))
    req = urllib.request.Request(u, headers={
        "Accept": "application/json", "X-Subscription-Token": key,
        "User-Agent": "dgtf-sa"})
    with _op().open(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    raw = ((d.get("web") or {}).get("results") or [])
    return {"ok": bool(raw), "engine": "brave", "query": q,
            "results": _norm_results(raw)}


def _serper_search(q, limit, timeout):
    key = _load_env_key("SERPER_API_KEY")
    if not key:
        return None
    body = json.dumps({"q": q, "num": max(1, min(limit, 10))}).encode()
    req = urllib.request.Request(
        "https://google.serper.dev/search", data=body,
        headers={"Content-Type": "application/json",
                 "X-API-KEY": key, "User-Agent": "dgtf-sa"})
    with _op().open(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    return {"ok": bool(d.get("organic")), "engine": "serper_google",
            "query": q, "results": _norm_results(d.get("organic") or [])}


def _google_cse_search(q, limit, timeout):
    key = _load_env_key("GOOGLE_API_KEY")
    cx = _load_env_key("GOOGLE_CSE_ID")
    if not key or not cx:
        return None
    u = ("https://www.googleapis.com/customsearch/v1?key=" +
         urllib.parse.quote(key) + "&cx=" + urllib.parse.quote(cx) +
         "&q=" + urllib.parse.quote(q) + "&num=" + str(max(1, min(limit, 10))))
    req = urllib.request.Request(u, headers={"User-Agent": "dgtf-sa"})
    with _op().open(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    return {"ok": bool(d.get("items")), "engine": "google_cse",
            "query": q, "results": _norm_results(d.get("items") or [])}


def web_search(query, limit=6, timeout=20, use_cache=True):
    q = str(query or "").strip()
    if not q:
        return {"ok": False, "error": "empty_query", "results": []}
    ck = "webv2|%s|%s" % (q, limit)
    if use_cache:
        c = _cache_get(ck)
        if isinstance(c, dict):
            c["cached"] = True
            return c
    errors = []
    for fn in (_deepseek_search, _tavily_search, _brave_search, _serper_search,
               _google_cse_search):
        try:
            r = fn(q, limit, timeout)
            if r and r.get("results"):
                r["cached"] = False
                _cache_put(ck, r)
                return r
            if r is not None and not r.get("results"):
                errors.append(fn.__name__ + ":empty")
        except Exception as exc:
            errors.append(fn.__name__ + ":" + type(exc).__name__)
    url = ("https://www.bing.com/search?q=" + urllib.parse.quote(q) +
           "&count=" + str(max(1, min(limit * 2, 20))) + "&setlang=en&cc=US")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                   "Accept-Language": "en-US,en;q=0.8"})
        html = _op().open(req, timeout=timeout).read().decode("utf-8", "replace")
        out = []
        for blk in re.findall(r'<li class="b_algo".*?</li>', html, re.S):
            m = re.search(r'<h2[^>]*>.*?<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
            if not m:
                continue
            u = _resolve_bing(m.group(1))
            title = _strip(m.group(2))
            sn = re.search(r'<p[^>]*>(.*?)</p>', blk, re.S)
            snippet = _strip(sn.group(1)) if sn else ""
            if not title or not u.startswith("http"):
                continue
            out.append({"title": title[:220], "url": u,
                        "snippet": snippet[:500]})
            if len(out) >= limit:
                break
        res = {"ok": bool(out), "engine": "bing_html", "query": q,
               "results": out, "cached": False, "provider_errors": errors[:4]}
        if out:
            _cache_put(ck, res)
        return res
    except Exception as exc:
        return {"ok": False, "engine": "none", "query": q, "results": [],
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160]),
                "provider_errors": errors[:4]}


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts = []
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ("script", "style", "noscript", "svg", "nav", "footer"):
            self.skip += 1
        if t == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style", "noscript", "svg", "nav", "footer") and self.skip:
            self.skip -= 1
        if t == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title and not self.title:
            self.title = data.strip()[:300]
        if not self.skip and data.strip():
            self.parts.append(data.strip())


def _browser_text(url, max_chars=20000):
    try:
        from selenium import webdriver
        from selenium.webdriver.edge.options import Options
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,900")
        drv = webdriver.Edge(options=o)
        try:
            drv.get(url)
            time.sleep(1.2)
            title = str(drv.title or "")
            txt = str(drv.execute_script(
                "return document.body ? document.body.innerText : ''"))
            return {"ok": bool(txt.strip()), "title": title,
                    "text": txt[:max_chars], "chars": len(txt),
                    "engine": "selenium_edge"}
        finally:
            drv.quit()
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def _deepseek_fetch(url, max_chars):
    key = _load_env_key("DGTF_API_KEY") or _load_env_key("DEEPSEEK_API_KEY")
    if not key:
        return None
    body = json.dumps({"url": url}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.deepseek.com/v1/tools/fetch", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key,
                 "User-Agent": "dgtf-sa"})
    with _op().open(req, timeout=40) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    txt = str(d.get("content") or "").strip()
    if not txt:
        return {"ok": False, "url": url, "error": "deepseek_fetch_empty"}
    title = ""
    for ln in txt.splitlines()[:8]:
        if ln.strip().startswith("#"):
            title = ln.strip().lstrip("#").strip()[:300]
            break
    return {"ok": True, "url": url, "title": title,
            "text": txt[:max_chars], "chars": len(txt),
            "engine": "deepseek_fetch"}


def _tavily_extract(url, max_chars):
    key = _load_env_key("TAVILY_API_KEY")
    if not key:
        return None
    body = json.dumps({"api_key": key, "urls": [url],
                       "extract_depth": "advanced",
                       "include_images": False}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.tavily.com/extract", data=body,
        headers={"Content-Type": "application/json",
                 "User-Agent": "dgtf-sa"})
    with _op().open(req, timeout=40) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    for x in (d.get("results") or []):
        txt = str(x.get("raw_content") or "").strip()
        if txt:
            return {"ok": True, "url": url,
                    "title": str(x.get("title") or "")[:300],
                    "text": txt[:max_chars], "chars": len(txt),
                    "engine": "tavily_extract"}
    return {"ok": False, "url": url,
            "error": "tavily_extract_empty_or_failed"}


def _jina_reader(url, max_chars):
    try:
        u = "https://r.jina.ai/" + url
        req = urllib.request.Request(u, headers={"User-Agent": UA})
        with _op().open(req, timeout=30) as r:
            txt = r.read(max_chars * 2).decode("utf-8", "replace")
        txt = re.sub(r"\s+", " ", txt).strip()[:max_chars]
        return {"ok": bool(txt), "url": url, "title": "Jina Reader",
                "text": txt, "chars": len(txt), "engine": "jina_reader"}
    except Exception as exc:
        return {"ok": False, "url": url,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def fetch_page(url, max_chars=20000, timeout=20):
    u = str(url or "").strip()
    if not u.startswith(("http://", "https://")):
        return {"ok": False, "error": "bad_scheme"}
    for _fn in (_deepseek_fetch, _tavily_extract, _jina_reader):
        try:
            _r = _fn(u, max_chars)
            if _r and _r.get("ok"):
                return _r
        except Exception:
            pass
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA,
                                                 "Accept-Language": "en-US,en;q=0.8"})
        with _op().open(req, timeout=timeout) as r:
            ctype = str(r.headers.get("Content-Type") or "")
            raw = r.read(max_chars * 4).decode("utf-8", "replace")
        if "pdf" in ctype.lower() or u.lower().endswith(".pdf"):
            return {"ok": False, "error": "pdf_not_supported", "url": u}
        p = _TextParser()
        p.feed(raw)
        txt = re.sub(r"\s+", " ", " ".join(p.parts)).strip()[:max_chars]
        if len(txt) < 200:
            b = _browser_text(u, max_chars=max_chars)
            if b.get("ok"):
                return {"ok": True, "url": u, "title": b.get("title") or p.title,
                        "text": b.get("text"), "chars": b.get("chars"),
                        "content_type": ctype, "engine": "selenium_edge"}
        return {"ok": bool(txt), "url": u, "title": p.title,
                "text": txt, "chars": len(txt), "content_type": ctype,
                "engine": "html"}
    except Exception as exc:
        return {"ok": False, "url": u,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def research(question, max_pages=2):
    s = web_search(question, limit=6)
    pages = []
    for x in s.get("results") or []:
        if len(pages) >= max_pages:
            break
        u = x.get("url")
        if not u:
            continue
        if any(d in u for d in ("youtube.com", "twitter.com", "x.com",
                                "facebook.com", "instagram.com")):
            continue
        f = fetch_page(u, max_chars=6000)
        if f.get("ok"):
            pages.append({"url": u, "title": f.get("title") or x.get("title"),
                          "excerpt": f.get("text", "")[:2500]})
    return {"ok": bool(s.get("results")), "query": question,
            "engine": s.get("engine"), "results": s.get("results") or [],
            "pages": pages}












def browser_ocr_click(url, target, max_chars=3000):
    u = str(url or "").strip()
    tgt = str(target or "").strip()
    if not u.startswith(("http://", "https://")) or not tgt:
        return {"ok": False, "error": "url_or_target_invalid"}
    import tempfile
    try:
        from selenium import webdriver
        from selenium.webdriver.edge.options import Options
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,1000")
        drv = webdriver.Edge(options=o)
        try:
            drv.get(u)
            time.sleep(1.0)
            fd, png = tempfile.mkstemp(suffix=".png")
            try:
                import os
                os.close(fd)
                drv.save_screenshot(png)
                from PIL import Image
                import winocr
                img = Image.open(png)
                r = winocr.recognize_pil_sync(img, "zh-Hans-CN")
                words = []
                for ln in (r.get("lines") or []):
                    for wd in (ln.get("words") or []):
                        words.append({"text": str(wd.get("text") or ""),
                                      "rect": wd.get("bounding_rect") or {}})
                low = tgt.lower()
                hit = None
                for wd in words:
                    if low in str(wd["text"]).lower():
                        hit = wd
                        break
                if hit is None:
                    return {"ok": False, "error": "target_text_not_found",
                            "url": u, "target": tgt,
                            "words": [w["text"] for w in words][:40]}
                rect = hit["rect"]
                dpr = float(drv.execute_script(
                    "return window.devicePixelRatio || 1") or 1)
                iw, ih = drv.execute_script(
                    "return [window.innerWidth, window.innerHeight]")
                sx = max(1.0, img.width / max(1.0, float(iw)))
                sy = max(1.0, img.height / max(1.0, float(ih)))
                cx = (float(rect.get("x") or 0) +
                      float(rect.get("width") or 0) / 2) / sx
                cy = (float(rect.get("y") or 0) +
                      float(rect.get("height") or 0) / 2) / sy
                drv.execute_script(
                    "var el=document.elementFromPoint(arguments[0],arguments[1]);"
                    "if(el){el.click();}", cx, cy)
                time.sleep(1.2)
                txt = str(drv.execute_script(
                    "return document.body ? document.body.innerText : ''"))
                return {"ok": True, "url": drv.current_url,
                        "title": str(drv.title or ""),
                        "clicked": hit["text"],
                        "coords": [round(cx, 1), round(cy, 1)],
                        "text": txt[:max_chars],
                        "engine": "selenium_ocr_click"}
            finally:
                try:
                    import os
                    os.unlink(png)
                except Exception:
                    pass
        finally:
            drv.quit()
    except Exception as exc:
        return {"ok": False, "url": u,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def browser_screenshot_ocr(url, max_chars=4000):
    u = str(url or "").strip()
    if not u.startswith(("http://", "https://")):
        return {"ok": False, "error": "bad_scheme", "url": u}
    import tempfile
    try:
        from selenium import webdriver
        from selenium.webdriver.edge.options import Options
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,1000")
        drv = webdriver.Edge(options=o)
        try:
            drv.get(u)
            time.sleep(1.0)
            fd, png = tempfile.mkstemp(suffix=".png")
            try:
                import os
                os.close(fd)
                drv.save_screenshot(png)
                from PIL import Image
                import winocr
                img = Image.open(png)
                r = winocr.recognize_pil_sync(img, "zh-Hans-CN")
                text = str(r.get("text") or "")
                lines = [str(x.get("text") or "") for x in (r.get("lines") or [])]
                return {"ok": bool(text.strip()), "url": drv.current_url,
                        "title": str(drv.title or ""),
                        "text": text[:max_chars], "lines": lines[:60],
                        "engine": "selenium_screenshot_winocr"}
            finally:
                try:
                    import os
                    os.unlink(png)
                except Exception:
                    pass
        finally:
            drv.quit()
    except Exception as exc:
        return {"ok": False, "url": u,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def browser_visual_gate(url, selector, expectation, max_chars=2000,
                        allow_text_fallback=True):
    u = str(url or "").strip()
    sel = str(selector or "").strip()
    exp = str(expectation or "").strip()
    if not sel or not exp:
        return {"ok": False, "error": "selector_and_expectation_required"}
    p = browser_probe(u, sel, screenshot=True)
    if not p.get("ok"):
        return {"ok": False, "error": "probe_failed",
                "detail": p.get("error")}
    fp = str(p.get("screenshot_path") or "")
    try:
        from dgtf_super_agent.src import vision
        v = vision.describe_image(
            fp, "Does this element show or match: %s ? "
                "Answer yes or no." % exp)
    except Exception as exc:
        return {"ok": False, "error": "vision_failed",
                "detail": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    vtext = str(v.get("text") or "")
    low = vtext.strip().lower()
    accepted = low.startswith("yes") or " yes" in low[:20]
    fallback = False
    if not accepted and allow_text_fallback:
        dom_text = str(p.get("text") or "")
        if exp.lower() in dom_text.lower():
            accepted = True
            fallback = True
    if not accepted:
        return {"ok": True, "gate": "rejected", "clicked": False,
                "expectation": exp, "vision_text": vtext[:300],
                "probe": {"selector": sel, "text": p.get("text"),
                          "id": p.get("id")},
                "screenshot_path": fp}
    r = browser_sequence(u, [
        {"action": "click", "selector": sel},
        {"action": "wait", "seconds": 0.6},
    ], max_chars=max_chars * 2)
    return {"ok": bool(r.get("ok")),
            "gate": "accepted_text_fallback" if fallback else "accepted",
            "clicked": True,
            "expectation": exp, "vision_text": vtext[:300],
            "text_fallback": fallback,
            "probe": {"selector": sel, "text": p.get("text"),
                      "id": p.get("id")},
            "screenshot_path": fp,
            "url": r.get("url"), "text": str(r.get("text") or "")[:max_chars],
            "error": r.get("error")}


def browser_sequence(url, steps, max_chars=5000, profile_dir=""):
    u = str(url or "").strip()
    if not u.startswith(("http://", "https://")):
        return {"ok": False, "error": "bad_scheme", "url": u}
    if not isinstance(steps, list) or not steps or len(steps) > 20:
        return {"ok": False, "error": "steps_invalid"}
    try:
        from selenium import webdriver
        from selenium.webdriver.common.by import By
        from selenium.webdriver.edge.options import Options
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,1000")
        if profile_dir:
            o.add_argument("--user-data-dir=" + str(profile_dir))
        drv = webdriver.Edge(options=o)
        try:
            drv.get(u)
            time.sleep(1.0)
            done = []
            probes = []
            probe_errors = []

            def _text_elements(tc):
                tc = str(tc or "").replace('"', "'")
                for tag in ("button", "a", "*"):
                    try:
                        cands = drv.find_elements(
                            By.XPATH,
                            '//%s[contains(normalize-space(.), "%s")]'
                            % (tag, tc))
                    except Exception:
                        cands = []
                    hit = []
                    for c in cands:
                        try:
                            if c.is_displayed():
                                hit.append(c)
                        except Exception:
                            pass
                    if hit:
                        return hit
                return []

            def _context_elements(container, target):
                container = str(container or "")
                target = str(target or "")
                script = r"""
var ct = arguments[0], tt = arguments[1];
var nodes = Array.prototype.slice.call(
    document.querySelectorAll('button,a'));
nodes = nodes.filter(function(n) {
    return (n.innerText || '').indexOf(tt) >= 0 && n.offsetParent;
});
var best = null, bestLen = 1e9;
nodes.forEach(function(n) {
    var p = n.parentElement;
    while (p) {
        var txt = p.innerText || '';
        if (txt.indexOf(ct) >= 0) {
            if (txt.length < bestLen) { bestLen = txt.length; best = p; }
            break;
        }
        p = p.parentElement;
    }
});
if (!best) return [];
return Array.prototype.slice.call(
    best.querySelectorAll('button,a')).filter(function(x) {
        return (x.innerText || '').indexOf(tt) >= 0 && x.offsetParent;
    });
"""
                try:
                    els = drv.execute_script(script, container, target)
                except Exception:
                    els = []
                out = []
                for c in els or []:
                    try:
                        if c.is_displayed():
                            out.append(c)
                    except Exception:
                        pass
                return out

            for st in steps:
                act = str((st or {}).get("action") or "")
                if act == "type":
                    el = drv.find_element(By.CSS_SELECTOR,
                                          str(st.get("selector") or ""))
                    el.clear()
                    el.send_keys(str(st.get("text") or ""))
                elif act == "click":
                    sels = st.get("selectors") or (
                        [st.get("selector")] if st.get("selector") else [])
                    found = None
                    find_err = ""
                    for sel in sels:
                        sel = str(sel or "")
                        if not sel:
                            continue
                        try:
                            found = drv.find_element(By.CSS_SELECTOR, sel)
                            break
                        except Exception as exc:
                            find_err = "%s: %s" % (
                                type(exc).__name__, str(exc)[:120])
                    if found is None and st.get("text"):
                        try:
                            found = drv.find_element(
                                By.PARTIAL_LINK_TEXT, str(st.get("text") or ""))
                        except Exception as exc:
                            find_err = "%s: %s" % (
                                type(exc).__name__, str(exc)[:120])
                    if (found is None and st.get("text_contains") and
                            not st.get("container_text")):
                        _hit_list = _text_elements(st.get("text_contains"))
                        if _hit_list:
                            _idx = int(st.get("index") or 0)
                            _idx = max(0, min(_idx, len(_hit_list) - 1))
                            found = _hit_list[_idx]
                    if found is None and st.get("container_text"):
                        _ct = str(st.get("container_text") or "")
                        _tt = str(st.get("text_contains") or
                                  st.get("text") or "")
                        _hl = _context_elements(_ct, _tt)
                        if _hl:
                            _idx = int(st.get("index") or 0)
                            _idx = max(0, min(_idx, len(_hl) - 1))
                            found = _hl[_idx]
                    if found is None:
                        return {"ok": False, "error": "click_not_found",
                                "selectors": sels, "detail": find_err,
                                "done": done}
                    clicked = False
                    click_err = ""
                    for attempt in range(2):
                        try:
                            found.click()
                            clicked = True
                            break
                        except Exception as exc:
                            click_err = "%s: %s" % (
                                type(exc).__name__, str(exc)[:120])
                            try:
                                drv.execute_script(
                                    "arguments[0].click();", found)
                                clicked = True
                                break
                            except Exception as exc2:
                                click_err = "%s: %s" % (
                                    type(exc2).__name__, str(exc2)[:120])
                                time.sleep(0.3)
                    if not clicked:
                        return {"ok": False, "error": "click_failed",
                                "detail": click_err, "done": done}
                elif act == "wait":
                    time.sleep(min(5.0, max(0.2, float(
                        st.get("seconds") or 1))))
                elif act == "scroll":
                    drv.execute_script(
                        "window.scrollBy(0, Math.max(300, window.innerHeight));")
                elif act == "press":
                    from selenium.webdriver.common.keys import Keys
                    el = drv.find_element(By.CSS_SELECTOR,
                                          str(st.get("selector") or "body"))
                    el.send_keys(getattr(Keys, str(st.get("key") or "ENTER")))
                elif act == "probe":
                    sels = st.get("selectors") or [st.get("selector") or ""]
                    found = None
                    last_err = ""
                    for sel in sels:
                        sel = str(sel or "")
                        if not sel:
                            continue
                        try:
                            el = drv.find_element(By.CSS_SELECTOR, sel)
                            found = (sel, el)
                            break
                        except Exception as exc:
                            last_err = "%s: %s" % (
                                type(exc).__name__, str(exc)[:120])
                    match_info = {}
                    if (found is None and st.get("text_contains")
                            and not st.get("container_text")):
                        _tc = str(st.get("text_contains") or "")
                        _hit_list = _text_elements(_tc)
                        if _hit_list:
                            _idx = int(st.get("index") or 0)
                            _idx = max(0, min(_idx, len(_hit_list) - 1))
                            found = ("text:" + _tc, _hit_list[_idx])
                            match_info = {"match_count": len(_hit_list),
                                          "match_index": _idx}
                    if found is None and st.get("container_text"):
                        _ct = str(st.get("container_text") or "")
                        _tt = str(st.get("text_contains") or
                                  st.get("text") or "")
                        _hl = _context_elements(_ct, _tt)
                        if _hl:
                            _idx = int(st.get("index") or 0)
                            _idx = max(0, min(_idx, len(_hl) - 1))
                            found = ("context:" + _ct + ":" + _tt, _hl[_idx])
                            match_info = {"match_count": len(_hl),
                                          "match_index": _idx}
                    if found is None:
                        if st.get("optional"):
                            probe_errors.append({"selectors": sels,
                                                 "error": last_err or "not_found"})
                        else:
                            return {"ok": False, "error": "probe_not_found",
                                    "selectors": sels, "done": done}
                    else:
                        sel, el = found
                        rect = el.rect or {}
                        probes.append({
                            "selector": sel,
                            "tag": str(el.tag_name or ""),
                            "id": str(el.get_attribute("id") or ""),
                            "match_count": match_info.get("match_count"),
                            "match_index": match_info.get("match_index"),
                            "text": str(el.text or "")[:300],
                            "rect": {"x": rect.get("x"), "y": rect.get("y"),
                                     "width": rect.get("width"),
                                     "height": rect.get("height")},
                            "displayed": bool(el.is_displayed()),
                            "enabled": bool(el.is_enabled())})
                        if st.get("screenshot"):
                            try:
                                import io as _io
                                from PIL import Image as _PILImage
                                from datetime import datetime as _dt
                                import hashlib as _hl
                                from pathlib import Path as _Path
                                _png = drv.get_screenshot_as_png()
                                _im = _PILImage.open(
                                    _io.BytesIO(_png)).convert("RGB")
                                _x = max(0, int(rect.get("x") or 0))
                                _y = max(0, int(rect.get("y") or 0))
                                _w = max(1, int(rect.get("width") or 1))
                                _h = max(1, int(rect.get("height") or 1))
                                _crop = _im.crop((_x, _y, min(_im.width, _x + _w),
                                                  min(_im.height, _y + _h)))
                                _tag = _hl.md5((u + sel).encode("utf-8")).hexdigest()[:8]
                                _outdir = (_Path(__file__).resolve().parents[2] /
                                           "dgtf_memory" / "evals" / "work" /
                                           "probe_crops")
                                _outdir.mkdir(parents=True, exist_ok=True)
                                _fp = _outdir / ("probe_" + _dt.now().strftime(
                                    "%Y%m%d_%H%M%S_%f") + "_" + _tag + ".png")
                                _crop.save(_fp, "PNG")
                                probes[-1]["screenshot_path"] = str(_fp)
                                probes[-1]["crop_width"] = _crop.width
                                probes[-1]["crop_height"] = _crop.height
                            except Exception as _se:
                                probes[-1]["screenshot_error"] = "%s: %s" % (
                                    type(_se).__name__, str(_se)[:200])
                elif act == "back":
                    drv.back()
                    time.sleep(1.0)
                elif act == "forward":
                    drv.forward()
                    time.sleep(1.0)
                elif act == "refresh":
                    drv.refresh()
                    time.sleep(1.0)
                elif act == "switch_tab":
                    idx = int(st.get("index") or 0)
                    handles = drv.window_handles
                    if idx < 0 or idx >= len(handles):
                        return {"ok": False, "error": "tab_index_invalid",
                                "tabs": len(handles), "done": done}
                    drv.switch_to.window(handles[idx])
                    time.sleep(0.5)
                elif act == "open_tab":
                    target = str(st.get("url") or "")
                    if target:
                        drv.execute_script(
                            "window.open(arguments[0], '_blank');", target)
                    else:
                        drv.execute_script("window.open('', '_blank');")
                    time.sleep(1.0)
                elif act == "close_tab":
                    drv.close()
                    handles = drv.window_handles
                    if handles:
                        drv.switch_to.window(handles[-1])
                    time.sleep(0.5)
                elif act == "switch_frame":
                    chain = st.get("chain")
                    if isinstance(chain, list) and chain:
                        for item in chain:
                            if isinstance(item, int):
                                drv.switch_to.frame(item)
                            else:
                                el = drv.find_element(
                                    By.CSS_SELECTOR, str(item))
                                drv.switch_to.frame(el)
                            time.sleep(0.2)
                    else:
                        sel = str(st.get("selector") or "").strip()
                        if sel:
                            el = drv.find_element(By.CSS_SELECTOR, sel)
                            drv.switch_to.frame(el)
                        else:
                            drv.switch_to.frame(int(st.get("index") or 0))
                    time.sleep(0.3)
                elif act == "default_content":
                    drv.switch_to.default_content()
                    time.sleep(0.3)
                else:
                    return {"ok": False, "error": "bad_action",
                            "action": act, "done": done}
                done.append(act)
                time.sleep(0.4)
            txt = str(drv.execute_script(
                "return document.body ? document.body.innerText : ''"))
            return {"ok": bool(txt.strip()), "url": drv.current_url,
                    "title": str(drv.title or ""), "done": done,
                    "probes": probes, "probe_errors": probe_errors,
                    "text": txt[:max_chars], "engine": "selenium_sequence"}
        finally:
            drv.quit()
    except Exception as exc:
        return {"ok": False, "url": u,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def browser_probe(url, selector, max_chars=2000, screenshot=False):
    u = str(url or "").strip()
    sel = str(selector or "").strip()
    if not u.startswith(("http://", "https://")):
        return {"ok": False, "error": "bad_scheme", "url": u}
    if not sel:
        return {"ok": False, "error": "selector_required"}
    try:
        from selenium import webdriver
        from selenium.webdriver.common.by import By
        from selenium.webdriver.edge.options import Options
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,1000")
        drv = webdriver.Edge(options=o)
        try:
            drv.get(u)
            time.sleep(0.8)
            el = drv.find_element(By.CSS_SELECTOR, sel)
            rect = el.rect or {}
            attrs = {}
            for k in ("id", "name", "type", "href", "value", "aria-label",
                      "placeholder", "class"):
                try:
                    v = el.get_attribute(k)
                except Exception:
                    v = None
                if v:
                    attrs[k] = str(v)[:200]
            body = str(drv.execute_script(
                "return document.body ? document.body.innerText : ''"))
            out = {"ok": True, "url": drv.current_url,
                   "title": str(drv.title or ""), "selector": sel,
                   "tag": str(el.tag_name or ""),
                   "text": str(el.text or "")[:500],
                   "rect": {"x": rect.get("x"), "y": rect.get("y"),
                            "width": rect.get("width"),
                            "height": rect.get("height")},
                   "displayed": bool(el.is_displayed()),
                   "enabled": bool(el.is_enabled()),
                   "attrs": attrs,
                   "text_body": body[:max_chars],
                   "engine": "selenium_probe"}
            if screenshot:
                try:
                    import io as _io
                    from PIL import Image as _PILImage
                    from datetime import datetime as _dt
                    png = drv.get_screenshot_as_png()
                    im = _PILImage.open(_io.BytesIO(png)).convert("RGB")
                    x = max(0, int(rect.get("x") or 0))
                    y = max(0, int(rect.get("y") or 0))
                    w = max(1, int(rect.get("width") or 1))
                    h = max(1, int(rect.get("height") or 1))
                    x2 = min(im.width, x + w)
                    y2 = min(im.height, y + h)
                    crop = im.crop((x, y, x2, y2))
                    import hashlib as _hl
                    tag = _hl.md5((u + sel).encode("utf-8")).hexdigest()[:8]
                    outdir = (Path(__file__).resolve().parents[2] /
                              "dgtf_memory" / "evals" / "work" /
                              "probe_crops")
                    outdir.mkdir(parents=True, exist_ok=True)
                    fp = outdir / ("probe_" + _dt.now().strftime(
                        "%Y%m%d_%H%M%S_%f") + "_" + tag + ".png")
                    crop.save(fp, "PNG")
                    out["screenshot_path"] = str(fp)
                    out["crop_width"] = crop.width
                    out["crop_height"] = crop.height
                except Exception as _se:
                    out["screenshot_error"] = "%s: %s" % (
                        type(_se).__name__, str(_se)[:200])
            return out
        finally:
            drv.quit()
    except Exception as exc:
        return {"ok": False, "url": u, "selector": sel,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


def browser_type(url, selector, text, max_chars=3000):
    u = str(url or "").strip()
    sel = str(selector or "").strip()
    val = str(text or "")
    if not u.startswith(("http://", "https://")):
        return {"ok": False, "error": "bad_scheme", "url": u}
    if not sel:
        return {"ok": False, "error": "selector_required"}
    try:
        from selenium import webdriver
        from selenium.webdriver.common.by import By
        from selenium.webdriver.edge.options import Options
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,1000")
        drv = webdriver.Edge(options=o)
        try:
            drv.get(u)
            time.sleep(1.0)
            el = drv.find_element(By.CSS_SELECTOR, sel)
            el.clear()
            el.send_keys(val)
            time.sleep(0.5)
            got = str(el.get_attribute("value") or "")
            body = str(drv.execute_script(
                "return document.body ? document.body.innerText : ''"))
            return {"ok": bool(got), "url": drv.current_url,
                    "title": str(drv.title or ""), "selector": sel,
                    "value": got, "text": body[:max_chars],
                    "engine": "selenium_type"}
        finally:
            drv.quit()
    except Exception as exc:
        return {"ok": False, "url": u,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def browser_click(url, text, max_chars=6000):
    u = str(url or "").strip()
    label = str(text or "").strip()
    if not u.startswith(("http://", "https://")):
        return {"ok": False, "error": "bad_scheme", "url": u}
    if not label:
        return {"ok": False, "error": "text_required"}
    try:
        from selenium import webdriver
        from selenium.webdriver.common.by import By
        from selenium.webdriver.edge.options import Options
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,1000")
        drv = webdriver.Edge(options=o)
        try:
            drv.get(u)
            time.sleep(1.0)
            el = None
            for by, sel in (
                    (By.PARTIAL_LINK_TEXT, label),
                    (By.XPATH, "//a[contains(normalize-space(.), '%s')]" % label),
                    (By.XPATH, "//*[normalize-space(text())='%s']" % label)):
                try:
                    el = drv.find_element(by, sel)
                    if el:
                        break
                except Exception:
                    el = None
            if el is None:
                return {"ok": False, "url": u, "error": "element_not_found",
                        "text": label}
            try:
                drv.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                el.click()
            except Exception:
                drv.execute_script("arguments[0].click();", el)
            time.sleep(1.5)
            txt = str(drv.execute_script(
                "return document.body ? document.body.innerText : ''"))
            return {"ok": bool(txt.strip()), "url": drv.current_url,
                    "title": str(drv.title or ""),
                    "text": txt[:max_chars], "chars": len(txt),
                    "clicked": label, "engine": "selenium_click"}
        finally:
            drv.quit()
    except Exception as exc:
        return {"ok": False, "url": u,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def browser_deep_fetch(url, scroll_steps=3, max_chars=20000):
    u = str(url or "").strip()
    if not u.startswith(("http://", "https://")):
        return {"ok": False, "error": "bad_scheme", "url": u}
    try:
        from selenium import webdriver
        from selenium.webdriver.edge.options import Options
        o = Options()
        o.add_argument("--headless=new")
        o.add_argument("--disable-gpu")
        o.add_argument("--no-sandbox")
        o.add_argument("--window-size=1280,1000")
        drv = webdriver.Edge(options=o)
        try:
            drv.get(u)
            time.sleep(1.0)
            for _ in range(max(1, min(int(scroll_steps), 8))):
                drv.execute_script(
                    "window.scrollBy(0, Math.max(400, window.innerHeight*0.9));")
                time.sleep(0.5)
            txt = str(drv.execute_script(
                "return document.body ? document.body.innerText : ''"))
            links = drv.execute_script(
                "return Array.from(document.querySelectorAll('a[href]'))"
                ".slice(0,80).map(a=>a.href)")
            return {"ok": bool(txt.strip()), "url": u,
                    "title": str(drv.title or ""),
                    "text": txt[:max_chars], "chars": len(txt),
                    "links": links[:40], "engine": "selenium_deep"}
        finally:
            drv.quit()
    except Exception as exc:
        return {"ok": False, "url": u,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


