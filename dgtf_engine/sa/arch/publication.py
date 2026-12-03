# -*- coding: utf-8 -*-
"""L8 产物发布层：staging → 审计 → 发布/阻止。

每 run 一个目录：dgtf_memory/super_agent_runs/<run_id>/
运行中只写 <run_id>/_staging/；审计通过才把文件搬到 <run_id>/。
审计 fail 时保留 staging 并写 BLOCKED.json，正式目录不出现产物。
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

from dgtf_engine.sa.arch import audit as audit_mod
from dgtf_engine.sa.arch import contracts


def runs_root(root=None) -> Path:
    return Path(root or contracts.default_root()) / "dgtf_memory" / "super_agent_runs"


def run_dir(root, run_id) -> Path:
    return runs_root(root) / contracts.sanitize_run_id(run_id)


def _serialize(data) -> str:
    if isinstance(data, (dict, list)):
        return json.dumps(data, ensure_ascii=False, indent=1)
    return str(data if data is not None else "")


def _write_text(path: Path, text: str, *, atomic: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not atomic:
        # staging 目录每次 run 新建、写完立即审计；直写省掉一次 open + 一次 rename
        # （实测 2ms/文件）。崩溃只会留下不完整 staging，审计会判 fail 阻断发布。
        path.write_text(text, encoding="utf-8")
        return
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _write_one(path: Path, data) -> None:
    _write_text(path, _serialize(data))


def stage(root, run_id: str, files: dict) -> dict:
    """把待发布文件写入 <run_id>/_staging/，返回 stage 信息。"""
    fd = run_dir(root, run_id)
    sd = fd / "_staging"
    if sd.exists():
        shutil.rmtree(sd, ignore_errors=True)
    sd.mkdir(parents=True, exist_ok=True)
    written = []
    texts = {}
    for name, data in dict(files or {}).items():
        safe = Path(str(name)).name
        if not safe or safe in (".", ".."):
            continue
        text = _serialize(data)
        _write_text(sd / safe, text, atomic=False)
        # ★ 性能：把刚写出的文本随 stage 结果带回，audit.post_output 直接复用，
        #   不再把 run.json/answer.md 从磁盘读一遍（实测 2 次 open ≈ 3-6ms）。
        if len(text) <= 2_000_000:
            texts[safe] = text
        written.append(safe)
    return {"schema": contracts.PUBLICATION_SCHEMA, "run_id": str(run_id),
            "stage_dir": str(sd), "final_dir": str(fd),
            "files": sorted(written), "staged": bool(written),
            "texts": texts}


def _unique(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    for i in range(1, 1000):
        p = dest.with_name("%s.dup%d%s" % (stem, i, suffix))
        if not p.exists():
            return p
    return dest.with_name("%s.dup%d%s" % (stem, int(time.time()), suffix))


def publish(stage_dir, reports) -> dict:
    """审计通过才发布；返回 publication 结果。"""
    sd = Path(stage_dir or "")
    fd = sd.parent
    agg = audit_mod.aggregate(reports)
    try:
        _write_one(sd / "audit.json", agg)
    except Exception:
        pass
    if agg.get("blocking"):
        blocked = {"schema": contracts.PUBLICATION_SCHEMA,
                   "reason": "audit_fail", "audit": agg,
                   "at": round(time.time(), 1)}
        try:
            _write_one(sd / "BLOCKED.json", blocked)
        except Exception:
            pass
        return {"schema": contracts.PUBLICATION_SCHEMA, "published": False,
                "blocked": True, "stage_dir": str(sd), "final_dir": str(fd),
                "files": [], "audit": agg, "reason": "audit_fail"}
    moved = []
    errors = []
    try:
        fd.mkdir(parents=True, exist_ok=True)
    except Exception as exc:  # noqa: BLE001
        errors.append(str(exc)[:200])
    for p in sorted(sd.iterdir()):
        if not p.is_file() or p.name in ("BLOCKED.json",):
            continue
        dest = _unique(fd / p.name)
        try:
            os.replace(p, dest)
            moved.append(dest.name)
        except Exception:
            try:
                shutil.copy2(p, dest)
                p.unlink()
                moved.append(dest.name)
            except Exception as exc:  # noqa: BLE001
                errors.append("%s: %s" % (p.name, str(exc)[:120]))
    try:
        if sd.is_dir() and not any(sd.iterdir()):
            sd.rmdir()
    except Exception:
        pass
    ok = (not errors) and bool(moved)
    return {"schema": contracts.PUBLICATION_SCHEMA, "published": bool(ok),
            "blocked": False, "stage_dir": str(sd), "final_dir": str(fd),
            "files": sorted(moved), "audit": agg, "errors": errors,
            "partial": str(agg.get("status") or "") == "warn"}


def write_sidecar(run_directory, name: str, data) -> str:
    p = Path(run_directory or "") / Path(str(name)).name
    _write_one(p, data)
    return str(p)


def prune(root=None, keep: int = 200) -> dict:
    """只保留最近 keep 个 run 目录；只动 super_agent_runs 下的普通目录。"""
    base = runs_root(root)
    if not base.is_dir():
        return {"ok": True, "removed": 0, "kept": 0}
    rows = []
    for p in base.iterdir():
        if not p.is_dir() or p.name.startswith("_"):
            continue
        try:
            rows.append((p.stat().st_mtime, p))
        except Exception:
            continue
    rows.sort(reverse=True)
    removed = 0
    for _ts, p in rows[max(1, int(keep or 200)):]:
        try:
            shutil.rmtree(p)
            removed += 1
        except Exception:
            pass
    return {"ok": True, "removed": removed,
            "kept": min(len(rows), max(1, int(keep or 200)))}


def artifact_list(run_directory) -> list:
    d = Path(run_directory or "")
    if not d.is_dir():
        return []
    out = []
    try:
        for p in sorted(d.iterdir()):
            if p.is_file():
                out.append({"name": p.name, "size": p.stat().st_size})
    except Exception:
        pass
    return out
