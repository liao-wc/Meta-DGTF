"""Safe code-iteration gate: propose, test, apply or rollback a source patch."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

NO_WINDOW = 0x08000000 if sys.platform.startswith("win") else 0


def _dir(root):
    p = Path(root) / "dgtf_memory" / "code_gate"
    (p / "backups").mkdir(parents=True, exist_ok=True)
    return p


def _proposals_path(root):
    return _dir(root) / "proposals.jsonl"


def _load_rows(root):
    p = _proposals_path(root)
    rows = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def _save_row(root, row):
    with open(_proposals_path(root), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + chr(10))


def list_proposals(root, limit=50):
    return _load_rows(root)[-max(1, int(limit or 50)):]


def _adapt_newlines(text, sample):
    """Match text newlines to the target file (CRLF/LF) before compare/patch."""
    text = str(text or "")
    if "\r\n" in str(sample or ""):
        return text.replace("\r\n", "\n").replace("\n", "\r\n")
    return text.replace("\r\n", "\n")


def propose(root, file_path, old, new, reason=""):
    """Create a pending patch proposal. Never writes the target file."""
    root = Path(root).resolve()
    fp = (root / str(file_path)).resolve()
    if root not in fp.parents and fp != root:
        raise ValueError("path_outside_root")
    if not fp.is_file():
        raise ValueError("file_not_found")
    with open(fp, "r", encoding="utf-8", errors="replace", newline="") as fh:
        _original = fh.read()
    old = _adapt_newlines(old, _original)
    new = _adapt_newlines(new, _original)
    if not old or old not in _original:
        raise ValueError("old_text_not_found")
    _dir(root)
    row = {"id": "patch-" + hashlib.sha1(
        (str(fp) + old + new + str(time.time())).encode("utf-8")).hexdigest()[:10],
        "file": str(fp.relative_to(root)),
        "old": old[:8000], "new": new[:8000], "reason": str(reason)[:1000],
        "status": "pending", "created": time.time()}
    _save_row(root, row)
    return row


def _run(cmd, cwd):
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                          timeout=180, creationflags=NO_WINDOW,
                          encoding="utf-8", errors="replace")


def apply(root, proposal_id, run_tests=True):
    """Apply a pending patch only if compile/tests succeed; rollback otherwise."""
    root = Path(root).resolve()
    rows = _load_rows(root)
    row = next((x for x in rows if str(x.get("id")) == str(proposal_id)), None)
    if not row or row.get("status") != "pending":
        return {"ok": False, "error": "proposal_not_pending"}
    fp = (root / str(row.get("file") or "")).resolve()
    if not fp.is_file():
        return {"ok": False, "error": "file_missing"}
    with open(fp, "r", encoding="utf-8", errors="replace", newline="") as fh:
        original = fh.read()
    old = _adapt_newlines(row.get("old") or "", original)
    new = _adapt_newlines(row.get("new") or "", original)
    if old not in original:
        # Backward compatibility for proposals created before newline adaptation.
        old_lf = str(row.get("old") or "").replace("\r\n", "\n")
        if old_lf and old_lf in original.replace("\r\n", "\n"):
            old = _adapt_newlines(old_lf, original)
            new = _adapt_newlines(row.get("new") or "", original)
    if old not in original:
        row["status"] = "stale"
        _save_row(root, row)
        return {"ok": False, "error": "old_text_missing"}
    backup = _dir(root) / "backups" / (str(proposal_id) + "." + fp.name + ".bak")
    backup.write_text(original, encoding="utf-8")
    patched = original.replace(old, new, 1)
    with open(fp, "w", encoding="utf-8", newline="") as fh:
        fh.write(patched)
    checks = []
    try:
        if fp.suffix == ".py":
            r = _run([sys.executable, "-m", "py_compile", str(fp)], root)
            checks.append({"name": "py_compile", "ok": r.returncode == 0,
                           "detail": (r.stderr or r.stdout)[-800:]})
            if r.returncode != 0:
                raise RuntimeError("py_compile_failed")
        if run_tests:
            r = _run([sys.executable, "-m", "unittest",
                      "dgtf_super_agent.tests.test_guard",
                      "dgtf_super_agent.tests.test_autonomy_systems"], root)
            checks.append({"name": "unit_tests", "ok": r.returncode == 0,
                           "detail": (r.stderr or r.stdout)[-1200:]})
            if r.returncode != 0:
                raise RuntimeError("unit_tests_failed")
        row.update({"status": "applied", "applied": time.time(), "checks": checks,
                    "backup": str(backup.relative_to(root))})
        _save_row(root, row)
        return {"ok": True, "proposal": row, "checks": checks}
    except Exception as exc:
        with open(fp, "w", encoding="utf-8", newline="") as fh:
            fh.write(original)
        row.update({"status": "rolled_back", "error": str(exc),
                    "checks": checks, "rolled_back": time.time()})
        _save_row(root, row)
        return {"ok": False, "error": str(exc), "proposal": row,
                "checks": checks}
