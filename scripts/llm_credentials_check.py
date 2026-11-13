#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LLM 凭据统一自检：所有大模型调用应使用 Super Agent 的 KEY。

检查项：
1) 运行时可解析的 key 来源必须是 Super_Agent_API_KEY；
2) .env 中历史别名（DGTF/DEEPSEEK/OPENAI）必须与 Super Agent KEY 一致；
3) 报告 key 指纹（不输出明文），便于验收比对。

用法：
  python scripts/llm_credentials_check.py --check   # 只校验
  python scripts/llm_credentials_check.py --write   # 同步 .env 别名（先备份）
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_app"))

try:
    from dgtf_app import llm_credentials as lc
except Exception:  # noqa: BLE001
    import llm_credentials as lc  # type: ignore

ENV = ROOT / ".env"
LEGACY = ("DGTF_API_KEY", "DEEPSEEK_API_KEY", "OPENAI_API_KEY")


def _env_map(text):
    out = {}
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", default=False)
    ap.add_argument("--write", action="store_true", default=False)
    args = ap.parse_args()
    try:
        lc.apply_env()
    except Exception:
        pass
    key, source = lc.resolve_key()
    raw = ENV.read_text(encoding="utf-8", errors="replace") if ENV.is_file() else ""
    env = _env_map(raw)
    mismatches = [n for n in LEGACY if env.get(n) and env.get(n) != key]
    missing = [n for n in LEGACY if not env.get(n)]
    fixed = []
    if args.write and key:
        if ENV.is_file():
            bak = ENV.with_name(".env.bak_" + time.strftime("%Y%m%d_%H%M%S"))
            bak.write_bytes(ENV.read_bytes())
        lines = raw.splitlines()
        out_lines = []
        seen = set()
        for line in lines:
            s = line.strip()
            name = s.split("=", 1)[0].strip() if (s and not s.startswith("#") and "=" in s) else ""
            if name in LEGACY:
                out_lines.append(name + "=" + key)
                seen.add(name)
                fixed.append(name)
            else:
                out_lines.append(line)
        for name in LEGACY:
            if name not in seen:
                out_lines.append(name + "=" + key)
                fixed.append(name)
        ENV.write_text("\n".join(out_lines).rstrip("\n") + "\n", encoding="utf-8")
        raw = ENV.read_text(encoding="utf-8", errors="replace")
        env = _env_map(raw)
        mismatches = [n for n in LEGACY if env.get(n) and env.get(n) != key]
        missing = [n for n in LEGACY if not env.get(n)]
    fingerprint = hashlib.sha256(key.encode()).hexdigest()[:10] if key else ""
    aliases_set = bool(key) and all(os.getenv(n) == key for n in LEGACY)
    ok = bool(key) and source == "Super_Agent_API_KEY" and not mismatches
    print(json.dumps({
        "ok": ok,
        "policy": "super_agent_key_only",
        "key_source": source,
        "key_fingerprint": fingerprint,
        "key_masked": ("***" + key[-4:]) if key else "",
        "env_file": str(ENV),
        "legacy_keys": list(LEGACY),
        "mismatched": mismatches,
        "missing": missing,
        "fixed": fixed,
        "runtime_aliases_set": aliases_set,
    }, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
