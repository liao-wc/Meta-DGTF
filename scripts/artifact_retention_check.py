# -*- coding: utf-8 -*-
"""Artifact retention manifest for offline SWE instances."""
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "dgtf_memory" / "evals" / "work"
REPORTS = ROOT / "docs" / "reports"
OUT_MD = REPORTS / "ARTIFACT_RETENTION.md"
OUT_JSON = ROOT / "dgtf_memory" / "evals" / "artifacts_manifest.json"


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    test_files = sorted(WORK.glob("swe_*_case/test_*.py"))
    evidences = [p for p in sorted(REPORTS.glob("swebench_*.json"))
                 if "real_summary" not in p.name]
    rows = []
    stem_re = re.compile(r"^swebench_(.+?)_\d{8}(?:_\d{6})?\.json$")
    for ev in evidences:
        m = stem_re.match(ev.name)
        token = m.group(1) if m else ev.stem
        try:
            d = json.loads(ev.read_text(encoding="utf-8"))
        except Exception:
            d = {}
        inst = str(d.get("instance_id") or token)
        match = None
        for tf in test_files:
            try:
                text = tf.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            _inst_tok = str(inst).split("__")[-1].replace("-", "")
            if (token in tf.name or token in tf.parent.name or
                    token in text or _inst_tok in text.replace("-", "")):
                match = tf
                break
        rows.append({"instance_id": inst,
                     "repo": str(d.get("repo") or ""),
                     "evidence": ev.name,
                     "case_file": str(match.relative_to(ROOT)) if match else None,
                     "replayable": bool(match),
                     "after_ok": bool(d.get("after_ok") or d.get("ok"))})
    present = sum(1 for r in rows if r["replayable"])
    out = {"schema": "dgtf.eval.artifact_manifest.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "replayable": present,
           "missing": [r["instance_id"] for r in rows if not r["replayable"]],
           "rows": rows}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")
    lines = ["# SWE 离线工件清单", "",
             "生成：%s" % out["ts"], "",
             "可重放：%d/%d" % (present, len(rows)), "",
             "| 实例 | 仓库 | 可重放 | 用例文件 |", "|---|---|---|---|"]
    for r in rows:
        lines.append("| %s | %s | %s | %s |" % (
            r["instance_id"], r["repo"], "yes" if r["replayable"] else "NO",
            r["case_file"] or "-"))
    if out["missing"]:
        lines += ["", "## 缺口", ""] + ["- %s" % x for x in out["missing"]]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "replayable": present,
                      "missing": out["missing"], "md": str(OUT_MD),
                      "json": str(OUT_JSON)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
