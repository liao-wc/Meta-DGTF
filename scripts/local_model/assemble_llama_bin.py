# -*- coding: utf-8 -*-
"""装配 llama-server 二进制并跑通首轮验证。

流程：合并分段 → 校验 ZIP → 解压到 tools/llama-b12811 → 定位 llama-server.exe
      → 打印版本 → （可选）启动并等 /v1/models。

用法：
    python scripts/local_model/assemble_llama_bin.py
    python scripts/local_model/assemble_llama_bin.py --start
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS = ROOT / "tools"
EXPECT = 370231244
OUT_ZIP = TOOLS / "llama-b12811-cuda.zip"
DEST = TOOLS / "llama-b12811"


def merge_parts() -> Path | None:
    a, b = TOOLS / "bin.a", TOOLS / "bin.b"
    if not (a.is_file() and b.is_file()):
        return None
    with OUT_ZIP.open("wb") as w:
        for p in (a, b):
            with p.open("rb") as r:
                shutil.copyfileobj(r, w, 1 << 22)
    return OUT_ZIP


def verify(zip_path: Path) -> list[str]:
    size = zip_path.stat().st_size
    print(f"zip={size:,} expected={EXPECT:,} diff={size - EXPECT:,}")
    if size != EXPECT:
        raise SystemExit("大小不符，分段没下完")
    z = zipfile.ZipFile(zip_path)
    bad = z.testzip()
    if bad:
        raise SystemExit(f"ZIP 损坏: {bad}")
    names = z.namelist()
    print(f"entries={len(names)}")
    return names


def extract(zip_path: Path, names: list[str]) -> Path:
    if DEST.exists():
        shutil.rmtree(DEST)
    DEST.mkdir(parents=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(DEST)
    hits = list(DEST.rglob("llama-server.exe"))
    if not hits:
        raise SystemExit(f"解压后找不到 llama-server.exe，内容前几项: {names[:10]}")
    return hits[0]


def probe_models(port: int, timeout: float = 180.0) -> dict | None:
    url = f"http://127.0.0.1:{port}/v1/models"
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(2)
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", action="store_true", help="解压后启动并等 /v1/models")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--n-cpu-moe", type=int, default=40)
    ap.add_argument("--ctx", type=int, default=4096)
    args = ap.parse_args(argv)

    zip_path = TOOLS / "llama-b12811-cuda.zip"
    if not (zip_path.is_file() and zip_path.stat().st_size == EXPECT):
        merged = merge_parts()
        if merged is None:
            if zip_path.is_file():
                print(f"已有 zip 但不完整: {zip_path.stat().st_size:,}")
            raise SystemExit("缺 bin.a / bin.b，下载未完成")
        zip_path = merged

    names = verify(zip_path)
    exe = extract(zip_path, names)
    print(f"EXE {exe}")

    try:
        out = subprocess.run([str(exe), "--version"], capture_output=True,
                             text=True, timeout=30, encoding="utf-8", errors="replace")
        print("VERSION", (out.stdout or out.stderr).strip()[:300])
    except Exception as e:
        print("VERSION 读取失败", type(e).__name__)

    if not args.start:
        return 0

    log = ROOT / "tmp" / "llama_server.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(ROOT / "scripts" / "local_model"
                               / "start_llama_server.py"),
           "--bin", str(exe), "--port", str(args.port),
           "--n-cpu-moe", str(args.n_cpu_moe), "--ctx", str(args.ctx)]
    print("START", " ".join(cmd))
    proc = subprocess.Popen(cmd, stdout=log.open("w", encoding="utf-8"),
                            stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    print(f"pid={proc.pid} log={log}")
    d = probe_models(args.port)
    if d is None:
        print("TIMEOUT 等待 /v1/models 失败，看日志：", log)
        return 1
    print("MODELS", json.dumps(d, ensure_ascii=False)[:300])
    return 0


if __name__ == "__main__":
    sys.exit(main())
