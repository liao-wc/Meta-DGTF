# -*- coding: utf-8 -*-
"""远端更新检查：签名清单 + 下载校验（不自动安装）。"""
from __future__ import annotations
import base64, hashlib, json, os, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CFG = Path(os.environ.get("DGTF_UPDATE_CONFIG") or ROOT / "docs" / "update_config.json")


def _cfg():
    try:
        return json.loads(CFG.read_text(encoding="utf-8")) if CFG.is_file() else {}
    except Exception:
        return {}


def _canon(m):
    return json.dumps({k: v for k, v in m.items() if k != "signature"},
                      sort_keys=True, ensure_ascii=False).encode("utf-8")


def verify_manifest(man: dict, public_key_b64: str) -> bool:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64)).verify(
            base64.b64decode(man.get("signature") or ""), _canon(man))
        return True
    except Exception:
        return False


def current_version() -> str:
    import re
    try:
        s = (ROOT / "dgtf_app" / "server.py").read_text(encoding="utf-8", errors="replace")
        m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', s)
        return m.group(1) if m else "0"
    except Exception:
        return "0"


def check():
    cfg = _cfg()
    url = str(cfg.get("manifest_url") or "").strip()
    if not url:
        return {"ok": True, "configured": False, "current": current_version(),
                "available": False, "reason": "manifest_url_not_configured"}
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            man = json.loads(r.read().decode("utf-8"))
        pub = str(cfg.get("public_key") or "").strip()
        verified = verify_manifest(man, pub) if pub else False
        if not verified:
            return {"ok": False, "configured": True, "error": "manifest_signature_invalid"}
        cur = current_version()
        return {"ok": True, "configured": True, "current": cur,
                "latest": man.get("version"), "available": str(man.get("version")) != cur,
                "manifest": man, "verified": True}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "configured": True, "error": f"{type(e).__name__}: {e}"}


def download(manifest: dict, out_dir=None):
    out = Path(out_dir or ROOT / "artifacts" / "updates"); out.mkdir(parents=True, exist_ok=True)
    url = str(manifest.get("url") or "")
    if not url:
        return {"ok": False, "error": "missing_url"}
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            data = r.read()
        got = hashlib.sha256(data).hexdigest()
        if got != str(manifest.get("sha256") or ""):
            return {"ok": False, "error": "sha256_mismatch", "got": got}
        name = Path(url.split("?")[0]).name or "update.bin"
        p = out / name
        p.write_bytes(data)
        return {"ok": True, "path": str(p), "sha256": got, "bytes": len(data)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
