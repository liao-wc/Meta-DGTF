# -*- coding: utf-8 -*-
"""启动 llama-server 跑 Qwen3.6-35B-A3B（6GB 显存 + MoE expert offload）。

为什么这么配：
  Qwen3.6-35B-A3B = 40 层 / 256 专家（top-8）/ embedding 2048。
  - 非专家部分（attention+norm+shared）4-bit 约 2.6GB → 放 GPU
  - 专家部分约 19GB → 全部 offload 到 CPU（34GB RAM 放得下）
  - `--n-cpu-moe N` = 前 N 层的 MoE 权重放 CPU；填 40 = 全部层

显存实测参考：6GB 卡上 `-ngl 99 --n-cpu-moe 40 -c 4096` 约用 3.2-4.2GB。

用法：
    python scripts/local_model/start_llama_server.py            # 默认 8080
    python scripts/local_model/start_llama_server.py --port 8080 --ctx 4096
    python scripts/local_model/start_llama_server.py --dry-run  # 只打印命令
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_BIN = ROOT / "tools" / "llama-b12811" / "llama-server.exe"
DEFAULT_MODEL = (ROOT / "local_model" / "models" / "Qwen3.6-35B-A3B-GGUF"
                 / "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf")


def find_bin(explicit: str | None) -> Path:
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise SystemExit(f"找不到 llama-server: {p}")
        return p
    for cand in [DEFAULT_BIN,
                 ROOT / "tools" / "llama-b12811" / "llama-server.exe",
                 ROOT / "tools" / "llama-cpu" / "llama-server.exe",
                 ROOT / "tools" / "llama.cpp" / "llama-server.exe"]:
        if cand.is_file():
            return cand
    hits = list((ROOT / "tools").glob("**/llama-server.exe")) if (ROOT / "tools").is_dir() else []
    if hits:
        return hits[0]
    raise SystemExit("找不到 llama-server.exe；先解压 llama-b12811-bin-win-cuda-*.zip 到 tools/")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="启动 llama-server（MoE offload）")
    ap.add_argument("--bin", default=None, help="llama-server.exe 路径")
    ap.add_argument("--model", default=str(DEFAULT_MODEL))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--ctx", type=int, default=4096)
    ap.add_argument("--ngl", type=int, default=99, help="非专家层放 GPU 的层数")
    ap.add_argument("--n-cpu-moe", type=int, default=40,
                    help="前 N 层 MoE 专家放 CPU（Qwen3.6 共 40 层）")
    ap.add_argument("--threads", type=int, default=max(4, (os.cpu_count() or 8) - 2))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    exe = find_bin(args.bin)
    model = Path(args.model)
    if not model.is_file():
        raise SystemExit(f"找不到模型: {model}")

    # CPU 版没有 CUDA 后端，`-ngl` / `--n-cpu-moe` 无意义；按二进制自动裁剪
    is_cpu_build = ("cpu" in exe.parent.name.lower()
                    or "cpu" in exe.stem.lower())
    cmd = [
        str(exe), "-m", str(model),
        "--host", args.host, "--port", str(args.port),
        "-c", str(args.ctx),
    ]
    if not is_cpu_build:
        cmd += ["-ngl", str(args.ngl), "--n-cpu-moe", str(args.n_cpu_moe)]
    cmd += ["-t", str(args.threads), "--no-mmap", "--jinja"]
    print("CMD:", " ".join(cmd))
    print(f"model={model.stat().st_size/1e9:.2f} GB  ctx={args.ctx}  "
          f"build={'cpu' if is_cpu_build else 'cuda'}  "
          f"n_cpu_moe={args.n_cpu_moe}")
    if args.dry_run:
        return 0

    env = dict(os.environ)
    cuda = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.6\bin"
    if os.path.isdir(cuda) and cuda not in env.get("PATH", ""):
        env["PATH"] = cuda + os.pathsep + env.get("PATH", "")
    env.setdefault("CUDA_VISIBLE_DEVICES", "0")

    log = ROOT / "tmp" / "llama_server.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w", encoding="utf-8", errors="replace") as f:
        print(f"日志 → {log}")
        return subprocess.call(cmd, env=env, stdout=f, stderr=subprocess.STDOUT)


if __name__ == "__main__":
    sys.exit(main())
