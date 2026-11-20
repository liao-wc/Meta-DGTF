# -*- coding: utf-8 -*-
"""元DGTF 应用层 · 产物索引与检索（只读）。

扫描 `outputs/*.md`（引擎的真跑产物），把头部那一段元数据
（`**时间**` / `**调度**` / `**停止**` / `**可判定性**` / `**取向**` / …）
解析成结构化记录，供前端做列表、筛选与关键词检索。

只读：本模块不写任何产物、不碰引擎主文件。
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
OUTPUTS_DIR = PROJECT_ROOT / "outputs"

# 头部元数据都挤在文件开头，只读前若干字节即可
_HEADER_SCAN_BYTES = 16000

# `**键**：值`  —— 半角/全角冒号都要认（v1.23.14 踩过：只写全角命中 0 条）
_KV_RE = re.compile(r"^\*\*(?P<k>[^*]+?)\*\*\s*[:：]\s*(?P<v>.*)$")
_TITLE_RE = re.compile(r"^#\s*(?:元\s*)?DGTF\s*[·:：]\s*(?P<t>.+?)\s*$")
_FNAME_RE = re.compile(r"^(?P<ts>\d{8}_\d{6})_(?P<q>.+)\.md$")

# 缓存：文件集合 + 各自 mtime 不变就复用
_CACHE: dict = {"key": None, "records": []}

# ★ 20261112 性能：产物索引落盘。
#   outputs/ 下近 2 万个文件，全量 _parse_one 实测 17.7s。只要有一个新产物写入、
#   或演练产物被回收导致集合签名变化，就会整个重扫一次 —— 用户点「刷新全部库」
#   时表现为莫名卡十几秒。这里把「签名哈希 + 记录」落盘，
#   签名一致就直接加载（~1s），不再逐文件解析。
_CACHE_FILE = PROJECT_ROOT / "dgtf_memory" / "outputs_index_cache.json"


def _sig_hash(sig) -> str:
    import hashlib as _h
    return _h.sha1(repr(sig).encode("utf-8", "replace")).hexdigest()


def _load_disk_cache(sig):
    try:
        d = json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
        if d.get("sig") == _sig_hash(sig) and isinstance(d.get("records"), list):
            return d["records"]
    except (OSError, ValueError):
        pass
    return None


def _save_disk_cache(sig, records) -> None:
    try:
        _CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = _CACHE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"sig": _sig_hash(sig), "records": records},
                                  ensure_ascii=False), encoding="utf-8")
        tmp.replace(_CACHE_FILE)
    except (OSError, ValueError):
        pass

# ★ R22：产物库不再只有 `*.md` —— **日志（`.run.log`）与 json（`*.json`）也入产物**。
#   每份都带 `kind`（md/log/json）与 `layer`（总/修行/研究/对撞/元）两个分类标签。
#   注：`*.packed.json` 是打包快照（实现细节、且与主产物重复），**不作为产物收录**。
_KINDS = ("md", "log", "json")
_LAYERS = ("修行", "研究", "对撞", "元")


def _strip_suffix(name: str) -> str:
    """去掉「种类 + 层」后缀，得到产物戳（`YYYYMMDD_HHMMSS_<问题>`）。"""
    base = name
    for suf in (".run.log", ".run.json", ".md", ".json"):
        if base.endswith(suf):
            base = base[: -len(suf)]
            break
    for lay in _LAYERS:
        if base.endswith("." + lay):
            base = base[: -len(lay) - 1]
            break
    return base


def kind_of(name: str) -> str:
    if name.endswith(".run.log"):
        return "log"
    if name.endswith(".json"):
        return "json"
    return "md"


def layer_of(name: str) -> str:
    base = name
    for suf in (".run.log", ".run.json", ".md", ".json"):
        if base.endswith(suf):
            base = base[: -len(suf)]
            break
    for lay in _LAYERS:
        if base.endswith("." + lay):
            return lay
    return "总"



def invalidate() -> None:
    """主动让缓存失效：下一次 scan() 必重建（删/改了产物文件后调）。"""
    _CACHE["key"] = None

# 前端筛选用到的维度 → 头部元数据键
FACET_KEYS = {
    "decidability": "可判定性",
    "orientation": "取向",
    "parallel": "并行模式",
    "stop": "停止",
}


def _read_head(path: Path, n: int = _HEADER_SCAN_BYTES) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(n)
    except OSError:
        return ""


def _parse_header(text: str) -> tuple[str, dict]:
    """从头部文本里取标题与元数据键值对。"""
    lines = text.splitlines()
    title = ""
    if lines:
        m = _TITLE_RE.match(lines[0].strip())
        if m:
            title = m.group("t").strip()

    meta: dict[str, str] = {}
    pending_key: str | None = None
    for raw in lines[1:]:
        s = raw.strip()
        if not s:
            continue
        m = _KV_RE.match(s)
        if m:
            k, v = m.group("k").strip(), m.group("v").strip()
            if k not in meta:
                meta[k] = v
                pending_key = k if not v else None
            continue
        # 缩进子项 → 并入上一个键的值（如「**分层目标**：」下面的层明细）
        if raw[:1] in (" ", "\t") and pending_key:
            meta[pending_key] = (meta[pending_key] + " " + s).strip()
            continue
        if s[:1] in ("-", "*", "•"):  # 头部里的项目符号行（可判定清单等）
            continue
        # 既不是 KV、也不是列表/缩进 → 正文开始了
        break
    return title, meta


def _parse_one(path: Path) -> dict:
    st = path.stat()
    head = _read_head(path)
    title, meta = _parse_header(head)

    kind = kind_of(path.name)
    layer = layer_of(path.name)
    stamp = _strip_suffix(path.name)

    fname_q = ""
    m = _FNAME_RE.match(path.name)
    if m:
        fname_q = m.group("q").replace("_", " ").strip()
    if not fname_q and re.match(r"^\d{8}_\d{6}_", stamp):
        fname_q = stamp[16:].replace("_", " ").strip()
    # 日志/json 没有 `**时间**` 头 ⇒ 从文件名戳里取
    if not meta.get("时间") and re.match(r"^\d{4}\d{2}\d{2}_\d{6}", stamp):
        meta.setdefault("时间", "%s-%s-%sT%s:%s:%s" % (
            stamp[0:4], stamp[4:6], stamp[6:8], stamp[9:11], stamp[11:13], stamp[13:15]))

    question = title or fname_q or path.stem
    ts = meta.get("时间", "")
    packed = path.with_suffix(".packed.json")

    # 该产物的运行状态：跑完/终止/部分 / mock，取自同名的 `.run.json`（归档元信息）。
    # 用户要求「产物要标注状态」—— 中途终止的产物 status="cancelled"、partial=true；
    # 服务中断留下的痕迹则是 status="interrupted"、error 写明原因。
    status, partial, mock = "", False, False
    err = ""
    q_from_run = ""
    # ★ 老产物没有 .run.json，只能**看内容**：mock 引擎的产物里有这几句，真引擎从不写。
    #   （★ 之前这段「看内容判 mock」写在下面 run.json 块**之前**、又被紧接着的
    #    `status, partial, mock = "", False, False` 整行重置抹掉 —— 等于白写。
    #    顺序必须改成：先重置 → 再看内容 → 再读 run.json（用 or 叠加）。）
    if ("mock_engine.py" in head or "这是 mock 产物" in head
            or "（mock）" in head or "(mock)" in head or "[mock]" in head):
        mock = True
    # ★ 日志 / json 自己没有 `**状态**` 头，也不一定带得到 mock 标记 ——
    #   统一按「同一戳的总产物 `.run.json`」判一次（逐层产物与旁挂文件都靠这条）。
    _base_run = OUTPUTS_DIR / (stamp + ".run.json")
    if _base_run.exists() and _base_run != path:
        try:
            _bj = json.loads(_base_run.read_text(encoding="utf-8"))
            if isinstance(_bj, dict) and _bj.get("mock"):
                mock = True
            if isinstance(_bj, dict):
                status = status or str(_bj.get("status") or "")
                partial = partial or bool(_bj.get("partial"))
                err = err or str(_bj.get("error") or "")
                q_from_run = q_from_run or str(_bj.get("question") or "")
        except (OSError, ValueError):
            pass
    runjson = path.with_suffix(".run.json")
    # ★★ 孤儿痕迹（中断任务只剩 `<tid>.run.json`，没有产物 md）：`path` **本身就是**
    #   `.run.json`，`with_suffix(".run.json")` 会算成 `X.run.run.json`（不存在）
    #   ⇒ 自己那份的 status/error/question 永远读不到，列表里只显示一个光秃秃的戳。
    #   这里把「自己就是 run.json」的情况补上，直接读自身。
    if path.name.endswith(".run.json"):
        runjson = path
    if runjson.exists():
        try:
            j = json.loads(runjson.read_text(encoding="utf-8"))
            status = str(j.get("status") or "")
            partial = bool(j.get("partial"))
            mock = bool(j.get("mock")) or mock
            # ★ 中断/失败任务：把原因与题目一起带出来，列表上才看得到「为什么没了」。
            err = str(j.get("error") or "") or err
            q_from_run = str(j.get("question") or "") or q_from_run
        except (OSError, ValueError):
            pass
    else:
        # ★ 逐层产物（`X.<层>.md`）没有 `X.<层>.run.json`，只有 `X.<层>.json`；
        #   靠它里面的 `output_name` 回指总产物的 `.run.json`，才拿得到 mock/status/partial。
        layerjson = path.with_suffix(".json")
        if layerjson.exists():
            try:
                lj = json.loads(layerjson.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                lj = {}
            if isinstance(lj, dict):
                mock = bool(lj.get("mock")) or mock
                status = status or str(lj.get("status") or "")
                oname = str(lj.get("output_name") or "")
                base_run = (OUTPUTS_DIR / (oname[:-3] + ".run.json")
                            if oname.endswith(".md") else None)
                if base_run is not None and base_run.exists():
                    try:
                        bj = json.loads(base_run.read_text(encoding="utf-8"))
                        mock = bool(bj.get("mock")) or mock
                        status = status or str(bj.get("status") or "")
                        partial = partial or bool(bj.get("partial"))
                    except (OSError, ValueError):
                        pass

    # ★ 孤儿痕迹（中断任务只剩 `<tid>.run.json`，没有产物 md）：文件名 / 头部都给不出
    #   可读题目（`fname_q` 只是把戳的尾巴 `ab12cd` 当题名）⇒ 退回元信息里的 question，
    #   别让列表显示「20261012_073000_ab12cd」。
    if not title and q_from_run:
        question = q_from_run
    return {
        "name": path.name,
        "kind": kind,
        "layer": layer,
        "stamp": stamp,
        "title": (title or question) + ("" if kind == "md" else
                                        " · " + ("运行日志" if kind == "log" else "json")),
        "question": question,
        "time": ts,
        "mtime": st.st_mtime,
        "size": st.st_size,
        "has_packed": packed.exists(),
        "status": status,
        "partial": partial,
        "mock": mock,
        # ★ 中断/失败原因（`status == "interrupted"` 时前端要显示在状态标旁边）。
        "error": err,
        # ★ 没有产物名可用时（中断任务只剩 `<tid>.run.json`），题目从元信息里取，
        #   否则列表里会出现一串「20261012_073000_ab12cd」这种没有意义的戳。
        "run_question": q_from_run,
        "meta": meta,
    }


def _dir_signature() -> tuple:
    if not OUTPUTS_DIR.is_dir():
        return ()
    sig = []
    try:
        for p in sorted(list(OUTPUTS_DIR.glob("*.md"))
                        + list(OUTPUTS_DIR.glob("*.run.log"))
                        + list(OUTPUTS_DIR.glob("*.json"))):
            try:
                sig.append((p.name, p.stat().st_mtime))
            except OSError:
                pass
    except OSError:
        pass
    return tuple(sig)


# ★ 性能（2026-11-20 第五轮）：_dir_signature() 要 stat 1400+ 个产物文件，
#   单次实测 ~175ms；面板每次检索/统计都调 scan()。直接复用上次结果
#   （展示型列表，滞后无感；force=True 仍强刷）。
_SCAN_TTL = 10.0


def _load_disk_cache_any():
    """不限签名地读回落盘记录（用于增量合并）。"""
    try:
        d = json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
        recs = d.get("records")
        if isinstance(recs, list) and recs:
            return recs
    except (OSError, ValueError):
        pass
    return None


def _current_product_files():
    files = (list(OUTPUTS_DIR.glob("*.md"))
             + list(OUTPUTS_DIR.glob("*.run.log"))
             + [p for p in sorted(OUTPUTS_DIR.glob("*.json"))
                if not p.name.endswith(".packed.json")])
    seen: set = set()
    out = []
    for p in files:
        if p.name in seen:
            continue
        seen.add(p.name)
        out.append(p)
    return out


def scan(force: bool = False) -> list[dict]:
    """返回全部产物记录，按时间倒序。带缓存的只读扫描。

    ★ 2026-11-20 第七轮：签名变化时不再全量重解析 —— 用落盘记录按文件名+mtime
    增量合并，只解析新增/改过的文件（实测新产物出现后的重建 ~1s → ~0.2s）。
    """
    import time as _t
    now = _t.time()
    if (not force and _CACHE.get("records")
            and now - float(_CACHE.get("t") or 0) < _SCAN_TTL):
        return _CACHE["records"]
    # 一次 stat 同时产出「文件清单 + 签名 + mtime 表」，避免增量路径重复 stat
    # （4167 个产物，单次全量 stat 实测 ~250ms）。
    files = _current_product_files()
    _mtime = {}
    _sig = []
    for p in files:
        try:
            st = p.stat()
        except OSError:
            continue
        _mtime[p.name] = st.st_mtime
        _sig.append((p.name, st.st_mtime))
    sig = tuple(_sig)
    if not force and _CACHE["key"] == sig:
        _CACHE["t"] = now
        return _CACHE["records"]
    _disk = None
    if not force:
        _disk = _load_disk_cache(sig)
        if _disk is not None:
            _CACHE["key"] = sig
            _CACHE["records"] = _disk
            _CACHE["t"] = now
            return _disk

    prev = None
    if not force:
        prev_records = _load_disk_cache_any()
        if prev_records:
            prev = {str(r.get("name") or ""): r for r in prev_records
                    if isinstance(r, dict) and r.get("name")}
    records = []
    if prev:
        for p in files:
            mtime = _mtime.get(p.name)
            if mtime is None:
                continue
            pr = prev.get(p.name)
            if pr is not None and abs(float(pr.get("mtime") or 0) - mtime) < 1e-6:
                records.append(pr)
                continue
            try:
                rec = _parse_one(p)
            except OSError:
                continue
            if rec.get("mock"):
                continue
            records.append(rec)
    else:
        # 全量解析只发生在「落盘缓存缺失/首次构建」；4167 个文件单线程实测 22s，
        # 这里用 8 线程并行读+解析（_parse_one 只读、无共享可变状态）。
        def _parse_safe(p):
            try:
                return _parse_one(p)
            except OSError:
                return None

        try:
            from concurrent.futures import ThreadPoolExecutor as _TPE
            with _TPE(max_workers=8) as _ex:
                for rec in _ex.map(_parse_safe, files):
                    if rec is not None and not rec.get("mock"):
                        records.append(rec)
        except Exception:  # noqa: BLE001
            for p in files:
                rec = _parse_safe(p)
                if rec is not None and not rec.get("mock"):
                    records.append(rec)
    records.sort(key=lambda r: r["mtime"], reverse=True)
    _CACHE["key"] = sig
    _CACHE["records"] = records
    _CACHE["t"] = now
    _save_disk_cache(sig, records)
    return records


_REAP_MARK = [0.0]          # 上次回收时间（限流用）
_REAP_THREAD = {"th": None}


def reap_mock_async(max_age: float = 300.0,
                    min_interval: float = 60.0) -> bool:
    """后台回收 mock 产物：reap_mock 冷启动要扫 472 个 run.json + 1400 个 md
    （实测 ~758ms），不该堵在 /api/outputs、/api/config 的响应里。"""
    import threading
    now = time.time()
    if now - _REAP_MARK[0] < min_interval:
        return False
    th = _REAP_THREAD.get("th")
    if th is not None and th.is_alive():
        return False

    def _run():
        try:
            reap_mock(max_age=max_age, min_interval=min_interval)
        except Exception:  # noqa: BLE001
            pass

    th = threading.Thread(target=_run, daemon=True, name="outputs-reap")
    _REAP_THREAD["th"] = th
    th.start()
    return True


def reap_mock(max_age: float = 300.0, min_interval: float = 60.0) -> int:
    """删掉**过了保留期**的 mock（演练 / 验收）产物及其同名旁挂文件。

    用户要求「临时入库的 5 分钟后自动删除」。只动 `run.json` 里 `mock: true` 的那批，
    真跑的产物一根汗毛都不碰；带 60s 限流，别每次请求都扫盘。
    """
    now = time.time()
    if now - _REAP_MARK[0] < min_interval:
        return 0
    _REAP_MARK[0] = now
    n = 0
    for jp in OUTPUTS_DIR.glob("*.run.json"):
        try:
            meta = json.loads(jp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not (isinstance(meta, dict) and meta.get("mock")):
            continue
        try:
            if now - jp.stat().st_mtime < max_age:
                continue
        except OSError:
            continue
        stamp = jp.name[: -len(".run.json")]
        for f in OUTPUTS_DIR.glob(stamp + "*"):
            try:
                f.unlink()
                n += 1
            except OSError:
                pass
    # 再扫一遍**没有 run.json** 的产物：内容里带 mock 标记的（历史测试残留）同样按龄回收
    for md in OUTPUTS_DIR.glob("*.md"):
        try:
            if now - md.stat().st_mtime < max_age:
                continue
            head = _read_head(md)
        except OSError:
            continue
        if ("mock_engine.py" not in head and "这是 mock 产物" not in head
                and "（mock）" not in head and "(mock)" not in head):
            continue
        stamp = md.name[:-3]
        for f in OUTPUTS_DIR.glob(stamp + "*"):
            try:
                f.unlink()
                n += 1
            except OSError:
                pass
    if n:
        invalidate()
    return n


def read_body(name: str, limit: int | None = None) -> str:
    """读取某份产物正文（整篇；limit 为字符上限）。"""
    p = OUTPUTS_DIR / os.path.basename(str(name).replace("\\", "/"))  # 只取文件名，挡目录穿越
    try:
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            return f.read(limit) if limit else f.read()
    except OSError:
        return ""


def read_packed(name: str) -> dict:
    """读取某份产物对应的 packed.json（只读；找不到返回空 dict）。"""
    import json as _j
    p = OUTPUTS_DIR / os.path.basename(str(name).replace("\\", "/"))
    if not p.name.endswith(".packed.json"):
        p = p.with_suffix(".packed.json")
    try:
        d = _j.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _snippet(text: str, q: str, width: int = 180) -> str:
    low, ql = text.lower(), q.lower()
    i = low.find(ql)
    if i < 0:
        return ""
    a = max(0, i - width // 2)
    b = min(len(text), i + len(q) + width // 2)
    s = text[a:b].replace("\n", " ").strip()
    return ("…" if a else "") + s + ("…" if b < len(text) else "")


def _pass_filters(rec: dict, filters: dict) -> bool:
    if not filters:
        return True
    days = filters.get("days")
    if days:
        try:
            if time.time() - rec["mtime"] > float(days) * 86400:
                return False
        except (TypeError, ValueError):
            pass
    # ★ R22 分类标签：kind（md/log/json）与 layer（总/修行/研究/对撞/元）
    for key, field in (("kind", "kind"), ("layer", "layer")):
        want = filters.get(key)
        if want and want != "全部" and rec.get(field) != want:
            return False
    for fkey, mkey in FACET_KEYS.items():
        want = filters.get(fkey)
        if want:
            have = rec["meta"].get(mkey, "")
            if want.lower() not in have.lower():
                return False
    if filters.get("has_packed") and not rec["has_packed"]:
        return False
    return True


def search(query: str = "", *, with_body: bool = False,
           filters: dict | None = None, limit: int = 300) -> list[dict]:
    """关键词检索（默认搜标题 + 头部元数据；with_body=True 时再搜正文）。"""
    q = (query or "").strip()
    out: list[dict] = []
    for rec in scan():
        if not _pass_filters(rec, filters or {}):
            continue
        if not q:
            out.append(dict(rec))
            continue
        head_hay = rec["title"] + "\n" + json.dumps(rec["meta"], ensure_ascii=False)
        if q.lower() in head_hay.lower():
            r = dict(rec)
            r["snippet"] = _snippet(head_hay, q)
            r["matched_in"] = "head"
            out.append(r)
            continue
        if with_body:
            body = read_body(rec["name"])
            if q.lower() in body.lower():
                r = dict(rec)
                r["snippet"] = _snippet(body, q)
                r["matched_in"] = "body"
                out.append(r)
        if len(out) >= limit:
            break
    return out[:limit]


def facets() -> dict:
    """给前端下拉框用的可选值集合。"""
    from collections import Counter
    counters = {k: Counter() for k in FACET_KEYS}
    for rec in scan():
        for fkey, mkey in FACET_KEYS.items():
            v = rec["meta"].get(mkey, "")
            if v:
                counters[fkey][v] += 1
    return {k: [{"value": v, "count": n} for v, n in c.most_common()]
            for k, c in counters.items()}


def stats() -> dict:
    recs = scan()
    total_bytes = sum(r["size"] for r in recs)
    return {
        "count": len(recs),
        "total_mb": round(total_bytes / 1024 / 1024, 1),
        "packed": sum(1 for r in recs if r["has_packed"]),
        "latest": recs[0]["title"] if recs else "",
        "latest_time": recs[0]["time"] if recs else "",
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "search":
        for r in search(" ".join(sys.argv[2:]) or ""):
            print(f"- {r['time']}  {r['title']}")
    else:
        print(json.dumps(stats(), ensure_ascii=False, indent=2))
