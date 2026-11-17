# -*- coding: utf-8 -*-
"""人类签署密钥：密码解锁的 Ed25519 私钥，签署记录。"""
from __future__ import annotations
import base64, hashlib, json, os
from pathlib import Path

KEY_PATH = Path(os.environ.get("DGTF_HUMAN_SIGNOFF_KEY") or "dgtf_memory/human_signoff_key.json")
KEY_DIR = Path(os.environ.get("DGTF_HUMAN_SIGNOFF_KEY_DIR") or "dgtf_memory/human_signoff_keys")
MIN_LEN = 6


def _b64(x: bytes) -> str:
    return base64.b64encode(x).decode("ascii")


def _unb64(x) -> bytes:
    return base64.b64decode(x or "")


def _norm(reviewer: str) -> str:
    return str(reviewer or "").strip()


def _reviewer_hash(reviewer: str) -> str:
    return hashlib.sha256(_norm(reviewer).encode("utf-8")).hexdigest()[:16]


def reviewer_path(reviewer: str, key_dir=None) -> Path:
    return Path(key_dir or KEY_DIR) / (_reviewer_hash(reviewer) + ".json")


def has_key(reviewer: str = "", path=None) -> bool:
    return Path(path).is_file() if path else reviewer_path(reviewer).is_file()


def _derive(password: str, salt: bytes):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=240000)
    return kdf.derive(str(password).encode("utf-8"))


def create_key(password: str, reviewer: str, path=None) -> dict:
    if len(str(password or "")) < MIN_LEN:
        raise ValueError("password_too_short")
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    p = Path(path or reviewer_path(reviewer)); p.parent.mkdir(parents=True, exist_ok=True)
    salt = os.urandom(16); nonce = os.urandom(12)
    k = Ed25519PrivateKey.generate()
    raw = k.private_bytes(serialization.Encoding.Raw,
                          serialization.PrivateFormat.Raw,
                          serialization.NoEncryption())
    pub = k.public_key().public_bytes(serialization.Encoding.Raw,
                                      serialization.PublicFormat.Raw)
    ct = AESGCM(_derive(password, salt)).encrypt(nonce, raw, b"dgtf-human-key")
    data = {"schema": "dgtf.human_key.v1", "reviewer": _norm(reviewer),
            "reviewer_hash": _reviewer_hash(reviewer), "kdf": "pbkdf2-sha256",
            "iterations": 240000, "salt": _b64(salt), "nonce": _b64(nonce),
            "ciphertext": _b64(ct), "public_key": _b64(pub),
            "key_id": hashlib.sha256(pub).hexdigest()[:16]}
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def _load(path=None) -> dict:
    p = Path(path or KEY_PATH)
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def sign_dict_human(row: dict, password: str, path=None, create_if_missing=True) -> dict:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    reviewer = _norm(row.get("reviewer"))
    if not reviewer:
        raise ValueError("reviewer_required")
    p = Path(path) if path else reviewer_path(reviewer)
    if not p.is_file():
        if not create_if_missing:
            raise ValueError("key_missing")
        create_key(password, reviewer, p)
    data = _load(p)
    if str(data.get("reviewer_hash") or "") != _reviewer_hash(reviewer):
        raise ValueError("reviewer_key_mismatch")
    try:
        salt = _unb64(data.get("salt")); nonce = _unb64(data.get("nonce"))
        raw = AESGCM(_derive(password, salt)).decrypt(nonce, _unb64(data.get("ciphertext")), b"dgtf-human-key")
    except Exception:  # noqa: BLE001
        raise ValueError("bad_password")
    k = Ed25519PrivateKey.from_private_bytes(raw)
    canon = json.dumps({k: v for k, v in row.items() if k != "signature"},
                       sort_keys=True, ensure_ascii=False).encode("utf-8")
    sig = k.sign(canon)
    pub = k.public_key().public_bytes_raw()
    return {"alg": "ed25519-human", "key_id": data.get("key_id"),
            "reviewer_hash": _reviewer_hash(reviewer),
            "public_key": _b64(pub), "value": _b64(sig)}


def verify_dict(row: dict, sig: dict) -> bool:
    sig = sig or {}
    if sig.get("alg") not in ("ed25519-human", "ed25519"):
        return False
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        pub = _unb64(sig.get("public_key"))
        data = json.dumps({k: v for k, v in row.items() if k != "signature"},
                          sort_keys=True, ensure_ascii=False).encode("utf-8")
        Ed25519PublicKey.from_public_bytes(pub).verify(_unb64(sig.get("value")), data)
        rh = str(sig.get("reviewer_hash") or "")
        if rh and rh != _reviewer_hash(str(row.get("reviewer") or "")):
            return False
        return True
    except Exception:  # noqa: BLE001
        return False


def _decrypt_raw(data: dict, password: str) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    try:
        salt = _unb64(data.get("salt")); nonce = _unb64(data.get("nonce"))
        return AESGCM(_derive(password, salt)).decrypt(
            nonce, _unb64(data.get("ciphertext")), b"dgtf-human-key")
    except Exception:
        raise ValueError("bad_password")


def export_key(reviewer: str, password: str, out_path, path=None) -> dict:
    p = Path(path) if path else reviewer_path(reviewer)
    if not p.is_file():
        raise ValueError("key_missing")
    data = _load(p)
    _decrypt_raw(data, password)
    out = Path(out_path); out.parent.mkdir(parents=True, exist_ok=True)
    export = dict(data, exported_at=__import__("datetime").datetime.now(
        __import__("datetime").timezone.utc).isoformat(timespec="seconds"))
    out.write_text(json.dumps(export, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(out), "reviewer": data.get("reviewer"),
            "key_id": data.get("key_id")}


def import_key(src, reviewer: str = "", overwrite: bool = False, key_dir=None) -> dict:
    data = json.loads(Path(src).read_text(encoding="utf-8"))
    rv = reviewer or str(data.get("reviewer") or "")
    if not rv:
        raise ValueError("reviewer_required")
    if data.get("reviewer_hash") != _reviewer_hash(rv):
        raise ValueError("reviewer_key_mismatch")
    dest = reviewer_path(rv, key_dir)
    if dest.exists() and not overwrite:
        raise ValueError("key_exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(dest), "reviewer": rv, "key_id": data.get("key_id")}


def rotate_key(reviewer: str, password: str, new_password: str = "",
               new_keypair: bool = False, path=None) -> dict:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    import os, hashlib
    p = Path(path) if path else reviewer_path(reviewer)
    if not p.is_file():
        raise ValueError("key_missing")
    data = _load(p)
    raw = _decrypt_raw(data, password)
    new_password = str(new_password or password)
    if len(new_password) < MIN_LEN:
        raise ValueError("password_too_short")
    if new_keypair:
        priv = Ed25519PrivateKey.generate()
        raw = priv.private_bytes(serialization.Encoding.Raw,
                                 serialization.PrivateFormat.Raw,
                                 serialization.NoEncryption())
    else:
        priv = Ed25519PrivateKey.from_private_bytes(raw)
    pub = priv.public_key().public_bytes(serialization.Encoding.Raw,
                                         serialization.PublicFormat.Raw)
    salt = os.urandom(16); nonce = os.urandom(12)
    k = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                   iterations=240000).derive(new_password.encode())
    ct = AESGCM(k).encrypt(nonce, raw, b"dgtf-human-key")
    new = {"schema": "dgtf.human_key.v1", "reviewer": _norm(reviewer),
           "reviewer_hash": _reviewer_hash(reviewer), "kdf": "pbkdf2-sha256",
           "iterations": 240000, "salt": _b64(salt), "nonce": _b64(nonce),
           "ciphertext": _b64(ct), "public_key": _b64(pub),
           "key_id": hashlib.sha256(pub).hexdigest()[:16]}
    retired = p.parent / "retired"
    retired.mkdir(parents=True, exist_ok=True)
    old_id = str(data.get("key_id") or "old")
    (retired / (old_id + ".json")).write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    p.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "reviewer": _norm(reviewer),
            "old_key_id": old_id, "new_key_id": new["key_id"],
            "new_keypair": bool(new_keypair),
            "retired_path": str(retired / (old_id + ".json"))}
