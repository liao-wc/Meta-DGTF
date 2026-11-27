# -*- coding: utf-8 -*-
"""合并分段下载的 GGUF 并校验字节数。

背景：分段下载时 TOTAL 用的是估算值 22,130,000,000，实际文件是
22,134,528,992 —— 少 4,528,992 字节。本脚本：
  1. 合并 8 段
  2. 与 ModelScope API 的精确 Size 对账
  3. 若短了，从断点补下缺失字节
  4. 用 GGUF magic + 文件大小双重校验

用法：
    python scripts/local_model/assemble_gguf.py
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DIR = ROOT / "local_model" / "models" / "Qwen3.6-35B-A3B-GGUF"
OUT = DIR / "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"
API = ("https://modelscope.cn/api/v1/models/unsloth/Qwen3.6-35B-A3B-GGUF/"
       "repo/files?Revision=master&Recursive=true")
DL = ("https://modelscope.cn/models/unsloth/Qwen3.6-35B-A3B-GGUF/"
      "resolve/master/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf")
N_PARTS = 8


def exact_size() -> int:
    with urllib.request.urlopen(API, timeout=20) as r:
        d = json.loads(r.read())
    for f in d.get("Data", {}).get("Files", []):
        if f.get("Path") == "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf":
            return int(f["Size"])
    raise SystemExit("API 里找不到目标文件")


def main() -> int:
    want = exact_size()
    parts = [DIR / f"q4km.part{i}" for i in range(N_PARTS)]
    missing = [str(p) for p in parts if not p.is_file()]
    if missing:
        raise SystemExit(f"缺分段: {missing}")
    got = sum(p.stat().st_size for p in parts)
    print(f"segments={len(parts)} bytes={got:,} expected={want:,} diff={want-got:,}")

    with OUT.open("wb") as w:
        for p in parts:
            with p.open("rb") as r:
                while True:
                    b = r.read(1 << 22)
                    if not b:
                        break
                    w.write(b)

    size = OUT.stat().st_size
    if size < want:
        print(f"补全尾部 {want - size:,} 字节 ...")
        req = urllib.request.Request(DL, headers={"Range": f"bytes={size}-{want-1}"})
        with urllib.request.urlopen(req, timeout=120) as r, OUT.open("ab") as w:
            while True:
                b = r.read(1 << 22)
                if not b:
                    break
                w.write(b)

    final = OUT.stat().st_size
    head = OUT.open("rb").read(4)
    ok = final == want and head in (b"GGUF", b"GGML")
    print(f"final={final:,} head={head!r} result={'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
