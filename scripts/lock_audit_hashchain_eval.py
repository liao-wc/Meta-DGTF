# -*- coding: utf-8 -*-
"""Lock audit hash chain unit checks."""
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    d = Path(tempfile.mkdtemp())
    p = d / "audit.jsonl"
    cp = d / "audit.cp.json"
    rows = []
    t0 = time.time()
    al.lock_audit_append({"action": "status", "path": "a"}, path=p, cp_path=cp)
    al.lock_audit_append({"action": "clean", "path": "a"}, path=p, cp_path=cp)
    v1 = al.lock_audit_verify(path=p, cp_path=cp)
    rows.append({"case": "chain_ok", "ok": bool(v1.get("ok")) and
                 v1.get("checked") == 2, "verify": v1})
    orig = p.read_text(encoding="utf-8")
    p.write_text(orig.replace("status", "tampered", 1), encoding="utf-8")
    v2 = al.lock_audit_verify(path=p, cp_path=cp)
    rows.append({"case": "tamper_detected",
                 "ok": not v2.get("ok") and any(
                     b.get("error") == "hash_mismatch"
                     for b in v2.get("broken") or []), "verify": v2})
    p.write_text("\n".join(orig.splitlines()[:-1]) + "\n", encoding="utf-8")
    v3 = al.lock_audit_verify(path=p, cp_path=cp)
    rows.append({"case": "truncated_detected",
                 "ok": not v3.get("ok") and any(
                     b.get("error") == "truncated"
                     for b in v3.get("broken") or []), "verify": v3})
    p2 = d / "b.jsonl"
    cp2 = d / "b.cp.json"
    al.lock_audit_append({"action": "status"}, path=p2, cp_path=cp2)
    v4 = al.lock_audit_verify(path=p2, cp_path=cp2)
    rows.append({"case": "single_ok", "ok": bool(v4.get("ok")),
                 "verify": v4})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.lock_audit_hashchain.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "lock_audit_hashchain_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
