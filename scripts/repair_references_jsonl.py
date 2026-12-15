# -*- coding: utf-8 -*-
"""修复 dgtf_memory/references.jsonl 中的半行损坏（只剔除不能解析为 JSON 的行）。

背景（2026-12-16 巡检 --deep）：references.jsonl 15616 行里 2 行是并发追加/截断
留下的碎片（读端 ReferenceMemory.load() 会跳过，但运行时数据完整性检查判 WARN）。
本脚本：
  - 默认 dry-run 只报告坏行号/字节数；
  - --apply 时先备份 references.jsonl.bak_<时间戳>，再原子写出只含有效 JSON 行的新文件
    （有效行逐字节原样保留，含原换行符）；坏行丢弃并在输出中列出。
用法：python scripts/repair_references_jsonl.py [--apply] [--path ...]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "dgtf_memory" / "references.jsonl"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=str(DEFAULT))
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    p = Path(a.path)
    if not p.is_file():
        print("SKIP: 文件不存在", p)
        return 0
    raw = p.read_bytes()
    lines = raw.splitlines(keepends=True)
    good, bad = [], []
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if not s:
            continue
        try:
            obj = json.loads(s.decode("utf-8"))
        except Exception:
            bad.append({"line": i, "bytes": len(ln),
                        "head": ln[:48].decode("utf-8", "replace")})
            continue
        if not isinstance(obj, dict):
            bad.append({"line": i, "bytes": len(ln),
                        "head": ln[:48].decode("utf-8", "replace")})
            continue
        good.append(ln)
    out = {"schema": "dgtf.repair.references_jsonl.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "path": str(p), "apply": bool(a.apply),
           "total_lines": len(lines), "good": len(good), "bad": len(bad),
           "bad_detail": bad[:20]}
    if a.apply and bad:
        bak = p.with_name(p.name + ".bak_" + time.strftime("%Y%m%d_%H%M%S"))
        bak.write_bytes(raw)
        tmp = p.with_name(p.name + ".repair.tmp")
        tmp.write_bytes(b"".join(good))
        os.replace(str(tmp), str(p))
        out["backup"] = str(bak)
        out["new_bytes"] = p.stat().st_size
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
