# -*- coding: utf-8 -*-
"""启动 llama-wackMall-hybrid（严格打法主力）或回退官方 llama.cpp。

本机 wackMall 二进制在 tools/llama-wackMall-hybrid-full/build-main-sm75-ninja/bin。
模型/模板/画像需放到 ASCII 路径（wackMall 的 Windows 文件打开不走 UTF-8 路径）。
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DROP = Path(os.getenv("DGTF_WACKMALL_DIR", r"D:\dgtf_local"))
BIN = (ROOT / "tools" / "llama-wackMall-hybrid-full" / "build-main-sm75-ninja"
       / "bin" / "llama-server.exe")
MODEL_SRC = (ROOT / "local_model" / "models" / "Qwen3.6-35B-A3B-GGUF"
             / "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf")
WACK = ROOT / "tools" / "llama-wackMall-hybrid-full"
TPL_SRC = WACK / "models" / "templates" / "Qwen-Fixed-v22.3.jinja"
PROFILE_SRC = WACK / "profiles" / "specialist-benchprompt.csv"
BW_SRC = WACK / "profiles" / "gtx1660-expert-bw.json"


def _ensure_ascii(name: str, src: Path, *, link: bool = False) -> Path:
    DROP.mkdir(parents=True, exist_ok=True)
    dst = DROP / name
    if dst.exists():
        return dst
    if link:
        try:
            os.link(src, dst)
            return dst
        except Exception:
            pass
    shutil.copy2(src, dst)
    return dst


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--ctx", type=int, default=8192)
    ap.add_argument("--expert-s", default="28")
    ap.add_argument("--warm-slots", default="0")
    ap.add_argument("--threads", default="8")
    ap.add_argument("--spec-type", default="")
    ap.add_argument("--spec-n-max", type=int, default=2)
    ap.add_argument("--draft-model", default="")
    ap.add_argument("--draft-ngl", default="all")
    ap.add_argument("--draft-n-max", type=int, default=4)
    ap.add_argument("--no-profile", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if not BIN.is_file():
        raise SystemExit("wackMall 二进制缺失: %s" % BIN)
    if not MODEL_SRC.is_file():
        raise SystemExit("模型缺失: %s" % MODEL_SRC)
    model = _ensure_ascii("qwen3.6-35b-a3b.gguf", MODEL_SRC, link=True)
    tpl = _ensure_ascii("Qwen-Fixed-v22.3.jinja", TPL_SRC)
    profile = _ensure_ascii("specialist-benchprompt.csv", PROFILE_SRC)
    bw = _ensure_ascii("gtx1660-expert-bw.json", BW_SRC)
    env = dict(os.environ)
    cuda = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.6\bin"
    if Path(cuda).is_dir():
        env["PATH"] = cuda + os.pathsep + env.get("PATH", "")
    env.update({
        "CUDA_VISIBLE_DEVICES": "0",
        "LLAMA_EXPERT_HOT": str(profile),
        "LLAMA_EXPERT_BW_PROFILE": str(bw),
        "LLAMA_EXPERT_S": str(args.expert_s),
        "LLAMA_EXPERT_WARM_SLOTS": str(args.warm_slots),
        "LLAMA_EXPERT_VRAM_RESERVE_MIB": "250",
        "LLAMA_EXPERT_COLD_FIRST": "1",
        "LLAMA_EXPERT_SHARED_HOT_IDS": "1",
        "LLAMA_EXPERT_SKIP_SENTINEL": "1",
        "LLAMA_EXPERT_CPU_REUSE_ROWS": "1",
        "LLAMA_EXPERT_CPU_MULTI_ROW": "1",
        "LLAMA_EXPERT_CPU_FUSED_GATE_UP": "1",
        "LLAMA_CMOE_PREFILL_BATCH": "3072",
        "LLAMA_CMOE_PREFILL_UBATCH": "3072",
        "LLAMA_CMOE_PREFILL_STEPDOWN": "1",
        "LLAMA_CMOE_DECODE_BATCH": "64",
        "LLAMA_CMOE_DECODE_UBATCH": "64",
        "LLAMA_ARG_ALIAS": "qwen3.6-35b-a3b",
    })
    cmd = [str(BIN), "-m", str(model), "-c", str(args.ctx), "-ngl", "99",
           "-cmoe", "-t", str(args.threads), "--host", "127.0.0.1",
           "--port", str(args.port), "--jinja", "--reasoning-budget", "0",
           "--chat-template-file", str(tpl)]
    if args.no_profile:
        env.pop("LLAMA_EXPERT_HOT", None)
        env.pop("LLAMA_EXPERT_BW_PROFILE", None)
    if args.spec_type == "mtp":
        cmd += ["--spec-type", "draft-mtp", "--spec-draft-n-max",
                str(args.spec_n_max), "--spec-draft-ngl", "auto"]
    if args.draft_model:
        draft = Path(args.draft_model)
        if not draft.is_file():
            raise SystemExit("draft 模型缺失: %s" % draft)
        env["LLAMA_ARG_N_GPU_LAYERS_DRAFT"] = str(args.draft_ngl)
        cmd += ["--spec-type", "draft-dflash", "--spec-draft-model", str(draft),
                "--spec-draft-n-max", str(args.draft_n_max),
                "--spec-draft-n-min", "1", "--spec-draft-p-min", "0.75"]
    print("CMD:", " ".join(cmd), flush=True)
    print("model=%s profile=%s" % (model, profile), flush=True)
    if args.dry_run:
        return 0
    log = ROOT / "tmp" / "wackmall_server.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    flags = 0
    if os.name == "nt":
        flags = 0x08000000 | 0x00000008  # CREATE_NO_WINDOW | DETACHED_PROCESS
    with log.open("w", encoding="utf-8", errors="replace") as f:
        return subprocess.call(cmd, cwd=str(DROP), env=env, stdout=f,
                               stderr=subprocess.STDOUT, creationflags=flags)


if __name__ == "__main__":
    raise SystemExit(main())