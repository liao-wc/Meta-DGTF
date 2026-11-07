# -*- coding: utf-8 -*-
"""可信时间戳接口骨架（离线 mock 优先；真实 TSA 留接口）。"""
from __future__ import annotations
import base64, hashlib, hmac, json, os, urllib.request
from datetime import datetime, timezone
from pathlib import Path

MOCK_KEY = Path(os.environ.get("DGTF_TS_MOCK_KEY") or "dgtf_memory/timestamp_mock.key")
CFG = Path(os.environ.get("DGTF_TSA_CONFIG") or "docs/tsa_config.json")


class TimestampProvider:
    name = "base"
    trusted = False

    def request(self, record_hash: str) -> dict:
        raise NotImplementedError


class MockTimestampProvider(TimestampProvider):
    name = "mock"
    trusted = False

    def _key(self) -> bytes:
        if not MOCK_KEY.is_file():
            MOCK_KEY.parent.mkdir(parents=True, exist_ok=True)
            MOCK_KEY.write_bytes(os.urandom(32))
        return MOCK_KEY.read_bytes()

    def request(self, record_hash: str) -> dict:
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
        body = {"provider": "mock", "hash_alg": "sha256", "hash": record_hash,
                "timestamp_utc": ts, "nonce": base64.b64encode(os.urandom(12)).decode("ascii")}
        raw = json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
        mac = hmac.new(self._key(), raw, hashlib.sha256).hexdigest()
        token = dict(body, mac=mac)
        return {"status": "mock_verified", "trusted": False, "provider": "mock",
                "hash": record_hash, "timestamp_utc": ts,
                "note": "本地 mock，不是可信第三方时间戳",
                "token": base64.b64encode(json.dumps(token, ensure_ascii=False,
                                                    sort_keys=True).encode("utf-8")).decode("ascii")}


class LANTSAProvider(TimestampProvider):
    name = "lan"
    trusted = True

    def __init__(self, tsa_url: str = ""):
        self.tsa_url = str(tsa_url or "").rstrip("/")

    def request(self, record_hash: str) -> dict:
        if not self.tsa_url:
            raise NotImplementedError("LAN TSA URL 未配置")
        from dgtf_v2.tsa_lan import load_or_create_token
        req = urllib.request.Request(
            self.tsa_url + "/api/timestamp",
            data=json.dumps({"hash": record_hash}).encode("utf-8"),
            method="POST", headers={"Content-Type": "application/json",
                                    "X-TSA-Token": load_or_create_token()})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8"))
        token = data.get("token") or {}
        from dgtf_v2.tsa_lan import verify_token
        v = verify_token(token)
        if not v.get("ok") or str(token.get("hash")) != str(record_hash):
            raise ValueError("lan_timestamp_invalid")
        return {"status": "lan_verified", "trusted": True, "trust_scope": "lan",
                "provider": "lan", "hash": record_hash,
                "timestamp_utc": token.get("timestamp_utc"),
                "note": "自建局域网 TSA：信任范围仅限部署方",
                "token": base64.b64encode(json.dumps(token, ensure_ascii=False,
                                                    sort_keys=True).encode("utf-8")).decode("ascii")}


class RFC3161Provider(TimestampProvider):
    name = "rfc3161"
    trusted = True

    def __init__(self, tsa_url: str = ""):
        self.tsa_url = tsa_url

    def request(self, record_hash: str) -> dict:
        raise NotImplementedError("RFC3161 TSA 尚未配置")


class OpenTimestampsProvider(TimestampProvider):
    name = "opentimestamps"
    trusted = True

    def request(self, record_hash: str) -> dict:
        raise NotImplementedError("OpenTimestamps 尚未配置")


def _provider(name: str, tsa_url: str = ""):
    n = str(name or "mock").lower()
    if n == "mock":
        return MockTimestampProvider()
    if n == "rfc3161":
        return RFC3161Provider(tsa_url)
    if n == "opentimestamps":
        return OpenTimestampsProvider()
    if n == "lan":
        return LANTSAProvider(tsa_url)
    raise ValueError("unknown_timestamp_provider")


def load_config() -> dict:
    try:
        return json.loads(CFG.read_text(encoding="utf-8")) if CFG.is_file() else {}
    except Exception:  # noqa: BLE001
        return {}


def anchor(record_hash: str, provider: str = "mock", tsa_url: str = "") -> dict:
    cfg = load_config() if (not provider or not tsa_url) else {}
    provider = provider or cfg.get("provider") or "mock"
    tsa_url = tsa_url or cfg.get("tsa_url") or ""
    if not str(record_hash or "").strip():
        return {"status": "failed", "trusted": False, "error": "empty_hash"}
    try:
        return _provider(provider, tsa_url).request(str(record_hash))
    except NotImplementedError as e:
        return {"status": "not_configured", "trusted": False,
                "provider": str(provider), "error": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"status": "failed", "trusted": False, "provider": str(provider),
                "error": f"{type(e).__name__}: {e}"}


def verify(record_hash: str, info: dict) -> dict:
    info = info if isinstance(info, dict) else {}
    if info.get("provider") == "lan":
        try:
            token = json.loads(base64.b64decode(info.get("token") or "").decode("utf-8"))
            from dgtf_v2.tsa_lan import verify_token
            v = verify_token(token)
            ok = v.get("ok") and str(token.get("hash")) == str(record_hash) and (
                not info.get("timestamp_utc") or info.get("timestamp_utc") == token.get("timestamp_utc"))
            return {"ok": bool(ok), "trusted": True, "trust_scope": "lan",
                    "provider": "lan", "timestamp_utc": token.get("timestamp_utc")}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "trusted": False, "error": str(e)}
    if info.get("provider") != "mock":
        return {"ok": False, "trusted": False, "reason": "unsupported_provider"}
    try:
        token = json.loads(base64.b64decode(info.get("token") or "").decode("utf-8"))
        mac = token.pop("mac", "")
        body = token
        exp = hmac.new(MOCK_KEY.read_bytes(),
                       json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8"),
                       hashlib.sha256).hexdigest()
        ok = (hmac.compare_digest(exp, mac) and token.get("hash") == record_hash
              and (not info.get("timestamp_utc") or info.get("timestamp_utc") == token.get("timestamp_utc")))
        return {"ok": bool(ok), "trusted": False, "provider": "mock",
                "timestamp_utc": token.get("timestamp_utc")}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "trusted": False, "error": str(e)}
