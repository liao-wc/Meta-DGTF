# -*- coding: utf-8 -*-
"""自建局域网 TSA：Ed25519 时间戳 token（非 RFC3161 标准实现）。"""
from __future__ import annotations
import base64, hashlib, json, os
from datetime import datetime, timezone
from pathlib import Path

KEY_PATH = Path(os.environ.get("DGTF_TSA_LAN_KEY") or "dgtf_memory/tsa_lan_ed25519.pem")
TOKEN_PATH = Path(os.environ.get("DGTF_TSA_TOKEN_FILE") or "dgtf_memory/tsa_lan.token")


def _b64(x: bytes) -> str:
    return base64.b64encode(x).decode("ascii")


def load_or_create_key(path=None):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    p = Path(path or KEY_PATH); p.parent.mkdir(parents=True, exist_ok=True)
    if not p.is_file():
        k = Ed25519PrivateKey.generate()
        p.write_bytes(k.private_bytes(serialization.Encoding.PEM,
                                      serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
    return serialization.load_pem_private_key(p.read_bytes(), password=None)


def public_key_b64(path=None) -> str:
    from cryptography.hazmat.primitives import serialization
    pub = load_or_create_key(path).public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return _b64(pub)


def make_token(record_hash: str, path=None) -> dict:
    k = load_or_create_key(path)
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    body = {"schema": "dgtf.tsa_lan_token.v1", "provider": "lan",
            "hash_alg": "sha256", "hash": str_record(record_hash),
            "timestamp_utc": ts}
    body["key_id"] = hashlib.sha256(base64.b64decode(public_key_b64(path))).hexdigest()[:16]
    body["public_key"] = public_key_b64(path)
    raw = json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
    body["signature"] = _b64(k.sign(raw))
    return body


def str_record(h):
    return str(h or "")


def verify_token(token: dict) -> dict:
    try:
        body = {k: v for k, v in token.items() if k != "signature"}
        raw = json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(token.get("public_key") or ""))
        pub.verify(base64.b64decode(token.get("signature") or ""), raw)
        return {"ok": True, "hash": token.get("hash"),
                "timestamp_utc": token.get("timestamp_utc"), "trusted": True,
                "trust_scope": "lan"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e), "trusted": False}


def load_or_create_token(path=None) -> str:
    env = str(os.environ.get("DGTF_TSA_TOKEN") or "").strip()
    if env:
        return env
    p = Path(path or TOKEN_PATH)
    try:
        tok = p.read_text(encoding="ascii").strip()
        if len(tok) >= 32:
            return tok
    except Exception:
        pass
    import secrets
    tok = secrets.token_hex(32)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(tok + "\n", encoding="ascii")
    return tok
