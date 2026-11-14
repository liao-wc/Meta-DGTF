#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Configure external outbox channels via env references (no secrets).

Examples:
  python scripts/configure_outbox_channel.py --channel github \
      --repo owner/repo --token-env GITHUB_TOKEN
  python scripts/configure_outbox_channel.py --channel feishu \
      --webhook-env FEISHU_WEBHOOK_URL --apply
"""
import argparse
import json
import ssl
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True, choices=["github", "feishu"])
    ap.add_argument("--repo", default="")
    ap.add_argument("--token-env", default="GITHUB_TOKEN")
    ap.add_argument("--webhook-env", default="FEISHU_WEBHOOK_URL")
    ap.add_argument("--apply", action="store_true",
                    help="write config; default dry-run")
    a = ap.parse_args()
    body = {"channel": a.channel, "enabled": True,
            "dry_run": not a.apply}
    if a.channel == "github":
        body.update({"repo": a.repo, "token_env": a.token_env})
    else:
        body.update({"webhook_env": a.webhook_env})
    req = urllib.request.Request(
        BASE + "/api/super_agent/outbox/credentials/configure?t=" + TOKEN,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, context=CTX, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": str(exc)[:300]},
                         ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(data, ensure_ascii=False, indent=2)[:4000])
    return 0 if data.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
