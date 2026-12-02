# -*- coding: utf-8 -*-
"""Fetch a public GitHub repo tarball into dgtf_memory/evals/repos."""
import argparse
import io
import json
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="owner/name")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--dest", default="dgtf_memory/evals/repos")
    a = ap.parse_args(argv)
    url = "https://codeload.github.com/%s/tar.gz/refs/tags/%s" % (
        a.repo, a.tag)
    out = ROOT / a.dest
    out.mkdir(parents=True, exist_ok=True)
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    print(json.dumps({"url": url}, ensure_ascii=False), flush=True)
    data = op.open(urllib.request.Request(
        url, headers={"User-Agent": "dgtf-bench"}), timeout=120).read()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        members = [m for m in tf.getmembers()
                   if "/tests/" not in m.name and "/docs/" not in m.name]
        tf.extractall(out, members=members, filter="data")
    print(json.dumps({"ok": True, "bytes": len(data),
                      "dest": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
