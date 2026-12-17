# -*- coding: utf-8 -*-
"""SA 知识治理判据：去重、时效排序、权威优先、脱敏证据、检索接线。"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_engine.sa import knowledge_governance as kg  # noqa: E402

checks = []


def ck(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if not cond else ""))


def main() -> int:
    now = time.time()
    fresh = {"title": "DeepSeek API 更新", "url": "https://api-docs.deepseek.com/news/x?ref=a",
             "claim": "新模型上线", "retrieved_at": now - 3600}
    dup_old = dict(fresh, url="https://api-docs.deepseek.com/news/x?ref=b",
                   claim="旧版本说法", retrieved_at=now - 86400 * 10)
    stale = {"title": "社区帖子", "url": "https://example.com/blog/post",
             "claim": "过时说法", "retrieved_at": now - 86400 * 200}
    unknown = {"title": "无时间条目", "url": "https://example.com/no-ts", "claim": "x"}
    rows = [unknown, stale, dup_old, fresh]
    g = kg.govern(rows, limit=10)
    ck("dedupe", len(g) == 3, len(g))
    ck("fresh_first", g[0]["claim"] == "新模型上线" and
       g[0]["_governance"]["entry_id"], g[0].get("claim"))
    ck("stale_last", g[-1]["_governance"]["status"] in ("stale", "unknown_age"),
       g[-1]["_governance"]["status"])
    ck("authority", g[0]["_governance"]["authority"] == 2,
       g[0]["_governance"]["authority"])
    ck("no_mutation", rows[0].get("_governance") is None)
    ck("canonical_url", kg._canon_url(fresh["url"]) == kg._canon_url(dup_old["url"]))

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        p = root / "dgtf_memory"
        p.mkdir(parents=True)
        (p / "agent_knowledge.jsonl").write_text(
            "\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n",
            encoding="utf-8")
        snap = kg.snapshot(root=str(root))
        ck("snapshot_ok", snap.get("ok") and snap.get("total") == 4,
           snap.get("error"))
        ck("snapshot_duplicates", snap.get("duplicates_removed") == 1,
           snap.get("duplicates_removed"))
        out = root / kg.SNAPSHOT_REL
        ck("snapshot_file", out.is_file() and out.stat().st_size > 0)

    src = (ROOT / "dgtf_engine" / "sa" / "arch" / "retrieval.py").read_text(
        encoding="utf-8", errors="replace")
    ck("wired_retrieval", "_govern_knowledge(read_knowledge" in src)

    n_fail = sum(1 for _, ok, _ in checks if not ok)
    print("TOTAL %d PASS %d FAIL %d knowledge_governance" %
          (len(checks), len(checks) - n_fail, n_fail))
    return 1 if n_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
