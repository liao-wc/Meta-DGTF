# -*- coding: utf-8 -*-
"""状态文件读缓存（按 stat 指纹失效）。

背景：App/SA 是长驻进程，feedback Q 表、action stats、semantic 模式等
小 JSON 每个 run 都要读；Windows 上单次 open 实测 4-6ms（安全软件扫描），
一次 run 十几次 open 会吃掉几十毫秒，而文件内容大多没变。

这里只做「按 (mtime_ns, size, ino) 判等」的解析结果缓存：
  · 读：stat 命中返回深拷贝（调用方可安全修改），未命中才真正 open；
  · 写：原子替换后同步刷新缓存，下一次读不再落盘；
  · 追加：note_append 维护行数缓存，避免 _prune 每次整文件重读。
跨进程写入会改变 stat，缓存自动失效，不改变任何数据语义。
"""
from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
from pathlib import Path

_LOCK = threading.RLock()
_PATH_LOCKS: dict[str, threading.RLock] = {}
_PATH_LOCKS_LOCK = threading.Lock()
_DIR_CACHE: set = set()
_JSON_CACHE: dict[str, tuple[tuple, object]] = {}
_LINE_CACHE: dict[str, tuple[tuple, int]] = {}
_HITS = {"json": 0, "line": 0, "miss": 0}


def _fingerprint(st) -> tuple:
    return (st.st_mtime_ns, st.st_size, getattr(st, "st_ino", 0) or 0)


def path_lock(path) -> threading.RLock:
    """同一路径的进程内读-改-写锁（可重入）。

    账本类 JSON（action_stats / backend_q / backend_circuit）都是
    load→改→store 事务；仅给 store_json 加锁不够，必须在整个事务外持有
    同一把锁，否则并发线程仍会互相覆盖。锁按绝对路径共享，因此不同
    FeedbackMemory/ActionStats 实例也互斥；RLock 允许多层封装复用。
    """
    try:
        key = os.path.abspath(str(Path(path)))
    except Exception:  # noqa: BLE001
        key = str(path)
    with _PATH_LOCKS_LOCK:
        lock = _PATH_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _PATH_LOCKS[key] = lock
        return lock


def ensure_dir(path) -> None:
    """建目录（进程内去重）；目录被外部删除时自动补建并重试。

    一次 run 里同一目录会被多次 mkdir(exist_ok=True)（实测 19 次/run，
    每次 ~0.2ms）。这里按路径去重；写入失败时调用方应 invalidate_dir。
    """
    p = Path(path)
    key = str(p)
    with _LOCK:
        if key in _DIR_CACHE:
            return
    p.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        _DIR_CACHE.add(key)


def invalidate_dir(path) -> None:
    with _LOCK:
        _DIR_CACHE.discard(str(path))
        _DIR_CACHE.discard(str(Path(path).parent))


def read_json(path, default=None):
    """读 JSON（缓存）；失败返回 default（默认 {}）。"""
    p = Path(path)
    empty = {} if default is None else default
    try:
        st = p.stat()
    except OSError:
        return empty
    key = _fingerprint(st)
    with _LOCK:
        hit = _JSON_CACHE.get(str(p))
    if hit is not None and hit[0] == key:
        with _LOCK:
            _HITS["json"] += 1
        try:
            return copy.deepcopy(hit[1])
        except Exception:
            return hit[1]
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return empty
    with _LOCK:
        _JSON_CACHE[str(p)] = (key, data)
        _HITS["miss"] += 1
    return copy.deepcopy(data)


def store_json(path, data, *, indent: int = 1) -> None:
    """原子写 JSON 并同步缓存。

    每次写用唯一临时文件（线程/进程间不共享 .tmp），避免并发 os.replace
    前的固定 tmp 互相覆盖或 PermissionError；事务一致性仍需调用方持
    path_lock()。
    """
    p = Path(path)
    ensure_dir(p.parent)
    tmp = None
    try:
        fd, tmp_name = tempfile.mkstemp(
            prefix=p.name + ".", suffix=".tmp", dir=str(p.parent))
        tmp = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, ensure_ascii=False, indent=indent))
        os.replace(tmp, p)
    except FileNotFoundError:
        invalidate_dir(p.parent)
        ensure_dir(p.parent)
        raise
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass
    try:
        key = _fingerprint(p.stat())
    except OSError:
        return
    with _LOCK:
        _JSON_CACHE[str(p)] = (key, data)


def line_count(path) -> int:
    """JSONL 行数（缓存）；用于 prune 阈值判断，避免每次整文件重读。"""
    p = Path(path)
    try:
        st = p.stat()
    except OSError:
        return 0
    key = _fingerprint(st)
    with _LOCK:
        hit = _LINE_CACHE.get(str(p))
    if hit is not None and hit[0] == key:
        with _LOCK:
            _HITS["line"] += 1
        return hit[1]
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    n = sum(1 for line in text.splitlines() if line.strip())
    with _LOCK:
        _LINE_CACHE[str(p)] = (key, n)
        _HITS["miss"] += 1
    return n


def note_append(path, n: int = 1) -> int:
    """记录「我方刚追加 n 行」：按新 stat 更新计数缓存，免下次重读。"""
    p = Path(path)
    try:
        st = p.stat()
    except OSError:
        return 0
    key = _fingerprint(st)
    with _LOCK:
        hit = _LINE_CACHE.get(str(p))
    if hit is None or hit[0] != key:
        # 冷缓存/外部已改动：整文件计数一次（每进程首次或外部写入后），
        # 当前文件已包含本次追加，直接以实际行数为准，避免把历史行数漏算。
        return line_count(p)
    count = int(hit[1]) + int(n)
    with _LOCK:
        _LINE_CACHE[str(p)] = (key, count)
    return count


def set_line_count(path, n: int) -> None:
    p = Path(path)
    try:
        key = _fingerprint(p.stat())
    except OSError:
        return
    with _LOCK:
        _LINE_CACHE[str(p)] = (key, max(0, int(n)))


def invalidate(path=None) -> None:
    with _LOCK:
        if path is None:
            _JSON_CACHE.clear()
            _LINE_CACHE.clear()
        else:
            key = str(Path(path))
            _JSON_CACHE.pop(key, None)
            _LINE_CACHE.pop(key, None)


def stats() -> dict:
    with _LOCK:
        return dict(_HITS, json_entries=len(_JSON_CACHE),
                    line_entries=len(_LINE_CACHE))
