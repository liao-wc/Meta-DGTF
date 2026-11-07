# -*- coding: utf-8 -*-
"""签署记录密码学签名：优先 Ed25519，缺失时回退 HMAC-SHA256。"""
from __future__ import annotations
import base64, hashlib, hmac, json, os
from pathlib import Path

KEY_PEM = Path(os.environ.get("DGTF_SIGNOFF_KEY") or "dgtf_memory/signoff_ed25519.pem")
HMAC_KEY = Path("dgtf_memory/signoff_hmac.key")


def _canon(d: dict) -> bytes:
    return json.dumps({k: v for k, v in d.items() if k != "signature"},
                      sort_keys=True, ensure_ascii=False).encode("utf-8")


def _ed_private():
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives import serialization
    except Exception:  # noqa: BLE001
        return None
    if not KEY_PEM.is_file():
        KEY_PEM.parent.mkdir(parents=True, exist_ok=True)
        k = Ed25519PrivateKey.generate()
        KEY_PEM.write_bytes(k.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption()))
    try:
        return serialization.load_pem_private_key(KEY_PEM.read_bytes(), password=None)
    except Exception:  # noqa: BLE001
        return None


def sign_dict(row: dict) -> dict:
    data = _canon(row)
    k = _ed_private()
    if k is not None:
        try:
            from cryptography.hazmat.primitives import serialization
            pub = k.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw)
            sig = k.sign(data)
            return {"alg": "ed25519", "key_id": hashlib.sha256(pub).hexdigest()[:16],
                    "public_key": base64.b64encode(pub).decode("ascii"),
                    "value": base64.b64encode(sig).decode("ascii")}
        except Exception:  # noqa: BLE001
            pass
    if not HMAC_KEY.is_file():
        HMAC_KEY.parent.mkdir(parents=True, exist_ok=True)
        HMAC_KEY.write_bytes(os.urandom(32))
    key = HMAC_KEY.read_bytes()
    return {"alg": "hmac-sha256", "key_id": hashlib.sha256(key).hexdigest()[:16],
            "value": hmac.new(key, data, hashlib.sha256).hexdigest()}


def verify_dict(row: dict, sig: dict) -> bool:
    sig = sig or {}
    data = _canon(row)
    try:
        if sig.get("alg") == "ed25519":
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
            pub = base64.b64decode(sig.get("public_key") or "")
            return Ed25519PublicKey.from_public_bytes(pub).verify(
                base64.b64decode(sig.get("value") or ""), data) is None
        if sig.get("alg") == "hmac-sha256":
            if not HMAC_KEY.is_file():
                return False
            key = HMAC_KEY.read_bytes()
            exp = hmac.new(key, data, hashlib.sha256).hexdigest()
            return hmac.compare_digest(exp, str(sig.get("value") or ""))
    except Exception:  # noqa: BLE001
        return False
    return False
