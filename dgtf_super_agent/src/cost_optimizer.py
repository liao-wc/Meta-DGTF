# -*- coding: utf-8 -*-
"""Lowest-cost LLM wrapper: deterministic cache + token estimate + stats.

Cache is content-addressed; repeated prompts never hit the API.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace


def _key(messages, model: str, max_tokens=None) -> str:
    raw = json.dumps({"m": messages, "model": model, "max": max_tokens},
                     ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def estimate_tokens(text) -> int:
    return max(1, len(str(text or "")) // 4)


def compress_messages(messages, max_chars=12000):
    """Keep the longest prompt under a char budget; preserve roles/order."""
    out = []
    total = 0
    for m in (messages or []):
        if isinstance(m, dict):
            c = str(m.get("content") or "")
            if total + len(c) > int(max_chars) > 0:
                room = max(200, int(max_chars) - total)
                c = c[:room] + "\n...[compressed]"
            out.append({**m, "content": c})
            total += len(c)
        else:
            out.append(m)
    return out


class CachingLLM:
    def __init__(self, llm, cache_dir=None, ttl_seconds=7 * 24 * 3600, budget_tokens=0,
                 max_prompt_chars=12000):
        self.llm = llm
        self.cache_path = Path(cache_dir or "runs/cache") / "llm_cache.json"
        self.ttl = int(ttl_seconds)
        self.calls = 0
        self.hits = 0
        self.estimated_input_tokens = 0
        self.budget_tokens = int(budget_tokens or 0)
        self.estimated_saved_tokens = 0
        self.budget_hit = False
        self.max_prompt_chars = int(max_prompt_chars or 0)

    def _load(self):
        try:
            return json.loads(self.cache_path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save(self, data):
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(data, ensure_ascii=False),
                                   encoding="utf-8")

    def chat(self, messages, **kwargs):
        messages = compress_messages(messages, self.max_prompt_chars)
        model = str(getattr(self.llm, "model", "unknown"))
        key = _key(messages, model, kwargs.get("max_tokens"))
        now = time.time()
        data = self._load()
        hit = data.get(key)
        if hit and now - float(hit.get("ts") or 0) < self.ttl:
            self.hits += 1
            self.estimated_saved_tokens += int(hit.get("tokens") or 0)
            return SimpleNamespace(content=str(hit.get("content") or ""), tool_calls=[])
        if self.budget_tokens and self.estimated_input_tokens >= self.budget_tokens:
            self.budget_hit = True
            raise RuntimeError("cost_budget_exceeded")
        resp = self.llm.chat(messages, **kwargs)
        self.calls += 1
        content = str(getattr(resp, "content", "") or "")
        tokens = sum(estimate_tokens(m.get("content") if isinstance(m, dict) else m)
                     for m in (messages or [])) + estimate_tokens(content)
        self.estimated_input_tokens += tokens
        data[key] = {"ts": now, "content": content, "tokens": tokens, "model": model}
        if len(data) > 5000:
            data = dict(sorted(data.items(), key=lambda kv: kv[1].get("ts") or 0)[-4000:])
        self._save(data)
        return resp

    def stats(self) -> dict:
        total = self.calls + self.hits
        return {"calls": self.calls, "hits": self.hits,
                "hit_rate": round(self.hits / total, 4) if total else 0.0,
                "estimated_tokens": self.estimated_input_tokens,
                "estimated_saved_tokens": self.estimated_saved_tokens,
                "budget_tokens": self.budget_tokens,
                "budget_hit": self.budget_hit,
                "cache_path": str(self.cache_path)}


def normalize_task(text) -> str:
    """Normalize wording for semantic run-cache hits (no external model)."""
    s = str(text or "").lower()
    for _w in ("请", "帮我", "帮忙", "一下", "谢谢", "please"):
        s = s.replace(_w, "")
    s = "".join(ch for ch in s if ch.isalnum())
    return s


def workspace_fingerprint(root, limit=800) -> str:
    """有界递归工作区指纹；检测 docs/src 等深层文件变化，防止旧缓存。"""
    import os as _os
    base = Path(root)
    rows = []
    skip = {"__pycache__", ".git", "outputs", "runs", "cache", "logs",
            "_audit_tmp", "_archive", "dgtf_memory", "node_modules",
            "backups", "_archive"}
    try:
        for dirpath, dirnames, filenames in _os.walk(base):
            dirnames[:] = sorted(d for d in dirnames
                                 if d not in skip and not d.startswith("."))
            for name in sorted(filenames):
                if name.startswith("."):
                    continue
                p = Path(dirpath) / name
                try:
                    st = p.stat()
                except Exception:
                    continue
                rows.append([str(p.relative_to(base)), int(st.st_mtime_ns),
                             int(st.st_size)])
                if len(rows) >= int(limit):
                    break
            if len(rows) >= int(limit):
                break
    except Exception:
        return ""
    raw = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


_SENSITIVE_KEYS = ("token", "secret", "password", "passwd", "api_key",
                   "apikey", "authorization", "credential", "cookie", "access_key")


def redact_for_cache(value):
    """缓存落盘前去掉明显敏感字段；不改变原始返回对象。"""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            kl = str(k).lower()
            if any(s in kl for s in _SENSITIVE_KEYS):
                out[k] = "***redacted***"
            else:
                out[k] = redact_for_cache(v)
        return out
    if isinstance(value, list):
        return [redact_for_cache(x) for x in value]
    if isinstance(value, str):
        import re as _re
        value = _re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+", r"\1***", value)
        value = _re.sub(r"sk-[A-Za-z0-9]{8,}", "sk-***", value)
        return value
    return value




def memory_fingerprint(root) -> str:
    """长期记忆文件指纹；记忆变化必须使答案缓存失效。"""
    path = Path(root) / "runs" / "v2main" / "global_memory.json"
    try:
        if not path.is_file():
            return "memory:absent"
        data = path.read_bytes()
        return "memory:" + hashlib.sha256(data).hexdigest()[:24]
    except Exception:
        return "memory:error"


@contextmanager
def key_lock(root, key, timeout=180.0):
    """跨进程按键加锁：同一缓存键只允许一次真实运行。"""
    base = Path(root) / "dgtf_memory" / "cache" / "locks"
    try:
        base.mkdir(parents=True, exist_ok=True)
    except Exception:
        yield
        return
    name = hashlib.sha256(str(key).encode("utf-8", "replace")).hexdigest()[:24]
    path = base / (name + ".lock")
    deadline = time.time() + max(1.0, float(timeout or 0))
    fd = None
    while True:
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode("ascii", "ignore"))
            break
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > max(60.0, float(timeout or 0) * 2):
                    path.unlink()
                    continue
            except Exception:
                pass
            if time.time() >= deadline:
                yield
                return
            time.sleep(0.1)
        except Exception:
            yield
            return
    try:
        yield
    finally:
        try:
            if fd is not None:
                os.close(fd)
        except Exception:
            pass
        try:
            path.unlink()
        except Exception:
            pass

class RunCache:
    """Whole-run result cache: identical task/root/model never calls the model again."""

    def __init__(self, path=None, ttl_seconds=24 * 3600):
        self.path = Path(path or "runs/cache/run_results.json")
        self.ttl = int(ttl_seconds)
        self.hits = 0
        self.misses = 0
        self.writes = 0

    def _load(self):
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _key(self, task, root, model, version, fingerprint=""):
        raw = json.dumps({"task": normalize_task(task), "root": str(Path(root).resolve()),
                          "model": str(model or ""), "version": str(version or ""),
                          "fp": str(fingerprint or "")},
                         ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, task, root, model, version="", fingerprint=""):
        key = self._key(task, root, model, version, fingerprint)
        data = self._load().get(key)
        if not data or time.time() - float(data.get("ts") or 0) >= self.ttl:
            self.misses += 1
            return None
        snap = data.get("snapshot")
        if not isinstance(snap, dict):
            self.misses += 1
            return None
        self.hits += 1
        return snap

    def put(self, task, root, model, snapshot, version="", fingerprint=""):
        key = self._key(task, root, model, version, fingerprint)
        data = self._load()
        data[key] = {"ts": time.time(),
                     "snapshot": redact_for_cache(snapshot)}
        if len(data) > 200:
            data = dict(sorted(data.items(), key=lambda kv: kv[1].get("ts") or 0)[-150:])
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)
        self.writes += 1

    def clear(self):
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
        except Exception:
            pass
        self.hits = self.misses = self.writes = 0

    def stats(self):
        return {"path": str(self.path), "ttl_seconds": self.ttl,
                "hits": self.hits, "misses": self.misses,
                "writes": self.writes,
                "entries": len(self._load() or {})}
