#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Safe external-channel configuration endpoint (dry-run, env references only)."""
import json
import ssl
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def post(data):
    req = urllib.request.Request(
        BASE + "/api/super_agent/outbox/credentials/configure?t=" + TOKEN,
        data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        gh = post({"channel": "github", "repo": "owner/repo",
                   "token_env": "GITHUB_TOKEN", "dry_run": True})
        check("configure.github_dry_run", gh.get("ok") is True
              and gh.get("dry_run") is True, gh)
        raw = json.dumps(gh, ensure_ascii=False).lower()
        check("configure.no_raw_secret", '"token":' not in raw
              and "ghp_" not in raw, "")
        fs = post({"channel": "feishu",
                   "webhook_env": "FEISHU_WEBHOOK_URL",
                   "dry_run": True})
        check("configure.feishu_dry_run", fs.get("ok") is True
              and len(fs.get("channels") or []) >= 1, fs)
        bad = post({"channel": "github", "repo": "owner/repo",
                    "token": "ghp_should_not_be_accepted", "dry_run": True})
        check("configure.reject_inline_secret",
              bad.get("ok") is False and bad.get("error") == "secrets_not_accepted",
              bad)
        bad2 = post({"channel": "github", "repo": "bad-repo", "dry_run": True})
        check("configure.require_repo", bad2.get("ok") is False
              and bad2.get("error") == "repo_required", bad2)
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
