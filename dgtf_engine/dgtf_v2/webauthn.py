# -*- coding: utf-8 -*-
"""WebAuthn 硬件密钥后端：注册/认证挑战与凭据存储。"""
from __future__ import annotations
import base64, json, os, time
from dataclasses import asdict, is_dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
STORE = Path(os.environ.get("DGTF_WEBAUTHN_STORE") or ROOT / "dgtf_memory" / "webauthn_credentials.json")
_CHALLENGE = {}
_STATE = {}
_TOKENS = {}


def _b64(b): return base64.urlsafe_b64encode(bytes(b)).decode().rstrip("=")
def _unb64(s):
    s = str(s); return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _jsonable(x):
    import enum
    if isinstance(x, enum.Enum): return x.value
    if isinstance(x, bytes): return _b64(x)
    if is_dataclass(x): return {k: _jsonable(v) for k, v in asdict(x).items()}
    if isinstance(x, dict): return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [_jsonable(v) for v in x]
    return x


def _load():
    try: return json.loads(STORE.read_text(encoding="utf-8")) if STORE.is_file() else {}
    except Exception: return {}


def _save(d):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def _server():
    from fido2.server import Fido2Server
    from fido2.webauthn import PublicKeyCredentialRpEntity
    rp = PublicKeyCredentialRpEntity(id="localhost", name="DGTF")
    return Fido2Server(rp, verify_origin=lambda o: o in (
        "https://localhost:8765", "http://localhost:8765",
        "https://127.0.0.1:8765", "http://127.0.0.1:8765"))


def _creds(reviewer):
    from fido2.webauthn import AttestedCredentialData
    d = _load(); out = []
    for b in ((d.get(str(reviewer)) or {}).get("credentials") or []):
        try: out.append(AttestedCredentialData(_unb64(b)))
        except Exception: pass
    return out


def begin_registration(reviewer: str) -> dict:
    from fido2.webauthn import PublicKeyCredentialUserEntity
    rv = str(reviewer or "").strip()
    if not rv: raise ValueError("reviewer_required")
    srv = _server(); creds = _creds(rv)
    user = PublicKeyCredentialUserEntity(id=rv.encode(), name=rv, display_name=rv)
    options, state = srv.register_begin(user, creds, user_verification="preferred")
    _STATE[("reg", rv)] = state
    return {"ok": True, "options": _jsonable(options)}


def complete_registration(reviewer: str, response: dict) -> dict:
    from fido2.webauthn import RegistrationResponse
    rv = str(reviewer or "").strip(); state = _STATE.pop(("reg", rv), None)
    if state is None: raise ValueError("challenge_missing")
    auth_data = _server().register_complete(state, RegistrationResponse.from_dict(response))
    cd = auth_data.credential_data
    d = _load(); row = d.setdefault(rv, {"credentials": []})
    row["credentials"].append(_b64(bytes(cd)))
    _save(d)
    return {"ok": True, "reviewer": rv, "credential_id": _b64(cd.credential_id)}


def begin_authentication(reviewer: str) -> dict:
    rv = str(reviewer or "").strip(); creds = _creds(rv)
    if not creds: raise ValueError("no_hardware_credential")
    options, state = _server().authenticate_begin(creds, user_verification="preferred")
    _STATE[("auth", rv)] = state
    return {"ok": True, "options": _jsonable(options)}


def complete_authentication(reviewer: str, response: dict) -> dict:
    from fido2.webauthn import AuthenticationResponse
    rv = str(reviewer or "").strip(); state = _STATE.pop(("auth", rv), None)
    if state is None: raise ValueError("challenge_missing")
    _server().authenticate_complete(state, _creds(rv), AuthenticationResponse.from_dict(response))
    tok = _b64(os.urandom(24)); _TOKENS[tok] = (rv, time.time() + 120)
    return {"ok": True, "reviewer": rv, "hardware_token": tok, "expires_in": 120}


def verify_hardware_token(reviewer: str, token: str) -> bool:
    row = _TOKENS.get(str(token))
    if not row: return False
    rv, exp = row
    return rv == str(reviewer) and time.time() <= exp


def has_credentials(reviewer: str) -> bool:
    return bool(_creds(str(reviewer or "").strip()))
