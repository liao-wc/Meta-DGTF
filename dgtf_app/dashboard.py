# -*- coding: utf-8 -*-
"""元DGTF 应用层 · 个人工作台读数（只读）。

把散在 outputs/ 里的三类痕迹聚成「我到底跑了多少、跑得怎样」的读数：

  *.md            主产物 / 层产物（层产物 = `<stamp>.<层>.md`，一次跑会多落几份）
  *.packed.json   该轮的 `llm_calls` / `llm_tokens` / `rounds`（引擎自己记的账）
  *.run.json      通过本工作台启动的那次跑（问题 / 状态 / 耗时 / 产物名）

全部是**纯函数 + 读盘**，不写任何文件、不碰引擎主文件。

★ 覆盖率必须报出来：packed.json 与 run.json 都是「后来才加的」，历史产物
  大量缺失。宁可显示「N/M 轮有读数」，也不要拿部分当成全体去报累计值。
"""

from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
OUTPUTS_DIR = PROJECT_ROOT / "outputs"

# 层产物的后缀（`_archive_layers` 落 <stamp>.<层>.md）
_LAYER_SUFFIX_RE = re.compile(r"\.(修行|研究|对撞|元)$")
# `20261010_125123_xxx.md` —— 主产物的一贯命名
_STAMP_RE = re.compile(r"^\d{8}_\d{6}_")
# 头部 `**停止**：自然 4 层 / 被截断（体力耗尽）0 层`
_STOP_NAT_RE = re.compile(r"自然\s*(\d+)\s*层")
_STOP_CUT_RE = re.compile(r"被截断[（(][^）)]*[）)]\s*(\d+)\s*层")

_HEADER_SCAN_BYTES = 16000

_CACHE: dict = {"key": None, "data": None}
# ★ 20261129：`_quality_index()` 要递归解析 outputs/ 下全部
#   *.packed.json（实测 2465 个 ⇒ 12.2s）。它只服务「归档缺 output_name
#   时按问题文本回退取质量」这一个展示字段，晚 60s 完全可接受。
#   加缓存前 /api/chats 首开 13.7~34s（selftest 的 15s 直接超时），
#   加缓存后约 0.7s。★ 列表条目本身不经过它（活任务走
#   engine_runner.list_tasks()），所以新会话的出现不受影响。
# 不想要缓存：_QI_TTL = 0.0 即退化为「每次都算」的旧行为。
_QI_CACHE: dict = {"key": None, "val": None, "t": 0.0}
# ★ 预热线程与首次请求会**同时**算一遍（17.8s，超过
#   selftest 的 15s）⇒ 加锁串行，进锁后再查一次缓存。
_QI_LOCK = threading.Lock()
# ★ 20261129：TTL 从 60s 拉到 600s。60s 的后果是「每分钟第一次
#   打开历史对话仍要等 12s」（selftest 15s 会踩线）。
#   主失效仍然靠指纹（packed 个数 + 最大 mtime），TTL 只是
#   「防永不失效」的兜底（mtime 精度 / 时钟回拨）。
_QI_TTL = 600.0


# ★ 性能（2026-11-20 第十一轮）：读数台重扫要解析 217 个 packed.json（1.6s）+
#   472 个 run.json（0.3s）+ 494 次读头部；按 (mtime_ns,size) 缓存解析结果，
#   产物新增时只解析变化的文件（实测冷扫 2.49s → 增量 ~0.2s）。
_PACKED_JSON_CACHE: dict = {}
_RUN_JSON_CACHE: dict = {}
_HEAD_TEXT_CACHE: dict = {}


def _read_head(path: Path, n: int = _HEADER_SCAN_BYTES) -> str:
    try:
        st = path.stat()
        key = (str(path), int(n), int(st.st_mtime_ns), int(st.st_size))
    except OSError:
        return ""
    hit = _HEAD_TEXT_CACHE.get(key)
    if hit is not None:
        return hit
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read(n)
    except OSError:
        return ""
    if len(_HEAD_TEXT_CACHE) > 6000:
        _HEAD_TEXT_CACHE.clear()
    _HEAD_TEXT_CACHE[key] = text
    return text


def _sig() -> tuple:
    """目录签名：文件名 + mtime 集合，变了才重扫。"""
    if not OUTPUTS_DIR.is_dir():
        return ()
    out = []
    for pat in ("*.md", "*.packed.json", "*.run.json"):
        try:
            for p in OUTPUTS_DIR.glob(pat):
                try:
                    out.append((p.name, p.stat().st_mtime))
                except OSError:
                    pass
        except OSError:
            pass
    return tuple(sorted(out))


def classify(names: list[str]) -> tuple[list[str], list[str]]:
    """把产物文件名分成（主产物, 层产物）。层产物不单独算作「跑了一轮」。"""
    main, layer = [], []
    for n in names:
        if not n.endswith(".md"):
            continue
        stem = n[:-3]
        if _LAYER_SUFFIX_RE.search(stem):
            layer.append(n)
        elif _STAMP_RE.match(n):
            main.append(n)
    return main, layer


def parse_stop(text: str) -> dict:
    """解析头部「停止」那一行 → {'natural':n, 'cut':n, 'shallow':bool}。

    ★ 这是仓库里已有的**浅跑判据**（见 2026-10-10 记忆）：
      「被截断（体力耗尽）」= 预算耗尽被切掉，不是想清楚了才停。
    """
    m = re.search(r"\*\*停止\*\*\s*[:：]\s*(.+)", text)
    if not m:
        return {"natural": 0, "cut": 0, "shallow": False, "known": False}
    line = m.group(1)
    nat = _STOP_NAT_RE.search(line)
    cut = _STOP_CUT_RE.search(line)
    n = int(nat.group(1)) if nat else 0
    c = int(cut.group(1)) if cut else 0
    return {"natural": n, "cut": c, "shallow": c > 0, "known": True}


def sum_packed(records: list[dict]) -> dict:
    """累计 packed.json 里的调用数与 token —— **纯函数**，records 由调用方喂。

    返回值带 `covered`（有读数的轮数），前端要把它和总数一起显示。
    """
    calls = tokens = 0
    covered = 0
    for r in records:
        c, t = r.get("llm_calls"), r.get("llm_tokens")
        if c is None and t is None:
            continue
        covered += 1
        calls += int(c or 0)
        tokens += int(t or 0)
    return {"calls": calls, "tokens": tokens, "covered": covered}


def _load_json_cached(p: Path, cache: dict) -> dict:
    try:
        st = p.stat()
        key = (int(st.st_mtime_ns), int(st.st_size))
    except OSError:
        return {}
    hit = cache.get(str(p))
    if hit is not None and hit[0] == key:
        return hit[1]
    try:
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    val = d if isinstance(d, dict) else {}
    if len(cache) > 4000:
        cache.clear()
    cache[str(p)] = (key, val)
    return val


def _load_packed(name: str) -> dict:
    return _load_json_cached(OUTPUTS_DIR / Path(name).name, _PACKED_JSON_CACHE)


def _load_run(name: str) -> dict:
    return _load_json_cached(OUTPUTS_DIR / Path(name).name, _RUN_JSON_CACHE)


def _to_ts(v, default: float = 0.0) -> float:
    """created_at 兼容 float/字符串（历史归档可能是 'YYYY-mm-dd HH:MM:SS'）。"""
    try:
        return float(v)
    except (TypeError, ValueError):
        try:
            import time as _t
            return float(_t.mktime(_t.strptime(str(v).strip(), "%Y-%m-%d %H:%M:%S")))
        except Exception:  # noqa: BLE001
            return float(default)


def _expected_quality(meta: dict):
    """从 run.json 的 mode.plan 取该次会话的预期 verified 率（无则 None）。"""
    try:
        plan = ((meta or {}).get("mode") or {}).get("plan") or {}
        qr = plan.get("quality_retry") or {}
        v = qr.get("expected_verified_pct")
        return (None if v is None else float(v))
    except Exception:  # noqa: BLE001
        return None


def _actual_quality(out_name: str) -> dict:
    """从 packed 取实测质量（无 packed 返回 {}）。"""
    try:
        import json as _j
        name = str(out_name or "")
        if not name:
            return {}
        base = name[:-3] if name.lower().endswith(".md") else name
        p = OUTPUTS_DIR / (base + ".packed.json")
        if not p.is_file():
            return {}
        d = _j.loads(p.read_text(encoding="utf-8", errors="replace"))
        q = d.get("quality") or {}
        aq = str(q.get("answer_quality") or "")
        return {"answer_quality": aq,
                "answer_ready": bool(q.get("answer_ready")),
                "verified": bool(aq == "verified" and q.get("answer_ready"))}
    except Exception:  # noqa: BLE001
        return {}


_FP_CACHE = {"t": 0.0, "val": (0, 0.0)}
_FP_TTL = 30.0


def _packed_fingerprint() -> tuple:
    """*.packed.json 集合的轻量指纹（数量 + 最大 mtime），用于缓存失效。

    成本实测 181ms —— 比 12.2s 便宜两个数量级，值得每次算。
    """
    now = time.time()
    if _FP_CACHE["t"] and now - _FP_CACHE["t"] < _FP_TTL:
        return _FP_CACHE["val"]
    n = 0
    mx = 0.0
    try:
        for p in OUTPUTS_DIR.rglob("*.packed.json"):
            n += 1
            try:
                m = p.stat().st_mtime
                if m > mx:
                    mx = m
            except OSError:
                pass
    except OSError:
        pass
    val = (n, round(mx, 3))
    _FP_CACHE.update({"t": now, "val": val})
    return val


def _quality_index(force: bool = False) -> dict:
    """问题文本 → 最新 packed 的实测质量（archive 无 output_name 时回退用）。

    ★ 带 60s 缓存（见 _QI_CACHE 注释）：key 用文件指纹，新 packed 落盘即失效。
    """
    _key = _packed_fingerprint()

    def _hit():  # 双检：进锁前 / 进锁后各查一次
        return (not force
                and _QI_CACHE["val"] is not None
                and _QI_CACHE["key"] == _key
                and (time.time() - _QI_CACHE["t"]) < _QI_TTL)

    if _hit():
        return _QI_CACHE["val"]
    with _QI_LOCK:
        if _hit():
            return _QI_CACHE["val"]
        return _quality_index_locked(_key)


_QI_DISK = OUTPUTS_DIR.parent / "dgtf_memory" / "dashboard_qi_cache.json"


def _quality_index_locked(_key: tuple) -> dict:
    """真正的全量解析（调用方已持 _QI_LOCK）。★ 第三十三轮：落盘缓存。

    质量索引要 rglob 全部 packed（~2465 个）并逐个解析，冷启动 7-8s；指纹
    （数量+最大 mtime）不变时无意义。把结果按指纹落盘，App 重启后直接复用。
    """
    try:
        _d = json.loads(_QI_DISK.read_text(encoding="utf-8"))
        if list(_d.get("key") or []) == list(_key):
            _idx_c = _d.get("idx") or {}
            if isinstance(_idx_c, dict) and _idx_c:
                _QI_CACHE.update({"key": _key, "val": _idx_c,
                                  "t": time.time()})
                return _idx_c
    except Exception:  # noqa: BLE001
        pass
    idx: dict = {}
    try:
        import json as _j
        for p in OUTPUTS_DIR.rglob("*.packed.json"):
            try:
                d = _j.loads(p.read_text(encoding="utf-8", errors="replace"))
                q = d.get("question")
                if not q:
                    continue
                qq = d.get("quality") or {}
                aq = str(qq.get("answer_quality") or "")
                idx[str(q)] = {"answer_quality": aq,
                               "answer_ready": bool(qq.get("answer_ready")),
                               "verified": bool(aq == "verified"
                                               and qq.get("answer_ready")),
                               "mtime": p.stat().st_mtime}
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        pass
    _QI_CACHE.update({"key": _key, "val": idx, "t": time.time()})
    try:
        _QI_DISK.parent.mkdir(parents=True, exist_ok=True)
        _QI_DISK.write_text(json.dumps({"key": list(_key), "idx": idx},
                                       ensure_ascii=False), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    return idx


def list_chats(limit: int = 80) -> list[dict]:
    """历次「会话」= 一次提交，按时间倒序；给「历史对话」用（只读）。

    两个来源合并、按 output_name / id 去重：
      · `outputs/*.run.json` 归档 —— **服务重启后仍在**（历史对话靠它不丢）；
      · 内存里的任务（`engine_runner.list_tasks()`）—— 有实时日志、可继续跟随，
        同一条会**覆盖**归档那份并把 `live` 置 True。
    """
    chats: dict[str, dict] = {}
    _qidx = {}

    def _archive_quality(meta, ref):
        qa = _actual_quality(str(meta.get("output_name") or ""))
        if qa:
            return qa
        if not ref:
            ref.update(_quality_index())
        hit = ref.get(str(meta.get("question") or ""))
        if not hit:
            return {}
        # ★ 时间窗：packed 与 run 创建时间相差 <=120s，防同名题串档
        try:
            created = _to_ts(meta.get("created_at"))
            if created and abs(float(hit.get("mtime") or 0) - created) > 120:
                return {}
        except Exception:  # noqa: BLE001
            pass
        return {k: hit[k] for k in ("answer_quality", "answer_ready",
                                    "verified")}

    # ① 归档（先铺底）
    for jp in OUTPUTS_DIR.glob("*.run.json"):
        stamp = jp.name[: -len(".run.json")]
        meta = _load_run(jp.name)
        if not meta:
            continue
        out = str(meta.get("output_name") or "")
        chats[out or stamp] = {
            "id": str(meta.get("id") or stamp),
            "question": str(meta.get("question") or stamp),
            "status": str(meta.get("status") or ""),
            "partial": bool(meta.get("partial")),
            "mock": bool(meta.get("mock")),
            "created_at": _to_ts(meta.get("created_at")),
            "started_at": meta.get("started_at"),
            "ended_at": meta.get("ended_at"),
            "output_name": out,
            # ★ 中断/失败的任务要能**看到原因**（用户明确要求「标注状态原因」）。
            "error": str(meta.get("error") or ""),
            "duration_sec": meta.get("duration_sec"),
            "archive_log": f"{stamp}.run.log",
            "archive_json": jp.name,
            "live": False,
            # ★ [V2.2.56] 预期 vs 实测（历史卡片可直接展示）
            "quality_expected": _expected_quality(meta),
            "quality_actual": (_actual_quality(out)
                               or _archive_quality(meta, _qidx)),
        }

    # ② 内存里的任务（活的那份覆盖归档）
    try:
        import engine_runner as _R          # 延迟导入：避免与 server 的启动顺序纠缠
        for t in _R.list_tasks():
            out = str(t.get("output_name") or "")
            key = out or str(t.get("id") or "")
            if not key:
                continue
            row = chats.get(key) or {"archive_log": "", "archive_json": ""}
            row.update({
                "id": str(t.get("id") or key),
                "question": str(t.get("question") or ""),
                "status": str(t.get("status") or ""),
                "partial": bool(t.get("partial")),
                "mock": bool(t.get("mock")),
                "created_at": float(t.get("created_at") or 0.0),
                "started_at": t.get("started_at"),
                "ended_at": t.get("ended_at"),
                "output_name": out,
                "error": str(t.get("error") or ""),
                "duration_sec": (round(t["ended_at"] - t["started_at"], 1)
                                 if t.get("started_at") and t.get("ended_at") else None),
                "live": True,
                "quality_expected": (_expected_quality(t.get("mode") or {})
                                     if not row.get("quality_expected")
                                     else row.get("quality_expected")),
                "quality_actual": (_actual_quality(out)
                                   or row.get("quality_actual") or {}),
            })
            chats[key] = row
    except Exception:  # noqa: BLE001   读不到内存任务不影响归档那部分
        pass

    rows = sorted(chats.values(),
                  key=lambda r: r.get("created_at") or 0.0, reverse=True)
    return rows[:limit]


def scan(force: bool = False) -> dict:
    """全量读数。带缓存（目录签名不变就复用）。"""
    key = _sig()
    if not force and _CACHE["key"] == key and _CACHE["data"]:
        return _CACHE["data"]

    mds: list[tuple[str, float]] = []
    packs: list[str] = []
    runs: list[str] = []
    if OUTPUTS_DIR.is_dir():
        try:
            for p in OUTPUTS_DIR.glob("*.md"):
                try:
                    mds.append((p.name, p.stat().st_mtime))
                except OSError:
                    pass
            packs = sorted(x.name for x in OUTPUTS_DIR.glob("*.packed.json"))
            runs = sorted(x.name for x in OUTPUTS_DIR.glob("*.run.json"))
        except OSError:
            pass

    main, layer = classify([n for n, _ in mds])
    mtime = dict(mds)
    now = time.time()

    # 主产物按时间倒序 + 最近窗口内的轮数
    main_sorted = sorted(main, key=lambda n: mtime.get(n, 0), reverse=True)
    d7 = sum(1 for n in main if now - mtime.get(n, 0) <= 7 * 86400)
    d30 = sum(1 for n in main if now - mtime.get(n, 0) <= 30 * 86400)

    # 停止判据：只看有该字段的主产物，覆盖率单报
    stop_known = stop_shallow = 0
    for n in main_sorted:
        s = parse_stop(_read_head(OUTPUTS_DIR / n))
        if s["known"]:
            stop_known += 1
            if s["shallow"]:
                stop_shallow += 1

    packed_recs = []
    for n in packs:
        d = _load_packed(n)
        if d:
            packed_recs.append(d)
    _packed = sum_packed(packed_recs)
    # 覆盖率不能超过主轮次总数（层产物/历史归档后尤其要封顶）。
    try:
        _packed["covered"] = min(int(_packed.get("covered") or 0),
                                 len(main))
    except Exception:
        pass

    hist = []
    for n in runs:
        d = _load_run(n)
        if not d:
            continue
        hist.append({
            "id": d.get("id", ""),
            "question": d.get("question", ""),
            "status": d.get("status", ""),
            "mock": bool(d.get("mock")),
            "engine": d.get("engine", ""),
            "duration_sec": d.get("duration_sec"),
            "ended_at": d.get("ended_at"),
            "output_name": d.get("output_name"),
            "error": d.get("error", ""),
        })
    hist.sort(key=lambda r: r.get("ended_at") or 0, reverse=True)

    total_bytes = 0
    for n, _ in mds:
        try:
            total_bytes += (OUTPUTS_DIR / n).stat().st_size
        except OSError:
            pass

    data = {
        "counts": {
            "main": len(main),
            "layer": len(layer),
            "total_files": len(mds),
            "total_mb": round(total_bytes / 1024 / 1024, 1),
            "d7": d7,
            "d30": d30,
        },
        "packed": _packed,
        "stop": {
            "known": stop_known,
            "shallow": stop_shallow,
            "natural": stop_known - stop_shallow,
        },
        "history": hist[:20],
        "latest": [
            {"name": n, "mtime": mtime.get(n, 0)} for n in main_sorted[:8]
        ],
    }
    _CACHE["key"] = key
    _CACHE["data"] = data
    return data


def invalidate() -> None:
    _CACHE["key"] = None
    _CACHE["data"] = None


if __name__ == "__main__":
    print(json.dumps(scan(), ensure_ascii=False, indent=2)[:2000])
