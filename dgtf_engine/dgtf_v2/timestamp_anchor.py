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
        import ssl as _ssl
        req = urllib.request.Request(
            self.tsa_url + "/api/timestamp",
            data=json.dumps({"hash": record_hash}).encode("utf-8"),
            method="POST", headers={"Content-Type": "application/json",
                                    "X-TSA-Token": load_or_create_token()})
        ctx = None
        if self.tsa_url.startswith("https://"):
            from dgtf_v2.tsa_tls import client_context
            ctx = client_context()
        with urllib.request.urlopen(req, timeout=8, context=ctx) as r:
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


def _rfc3161_certs(url: str):
    """按 TSA **主机名**取证书；绝不跨 TSA 混用。

    ★ 2026-12-12 修 bug：原实现不论 url 是哪个 TSA，一律读
      `freetsa_tsa.pem` / `freetsa_ca.pem`。实测把 URL 换成
      digicert / sectigo / ai.moda / dfn 后，拿 freetsa 的证书去验别人的
      签名，报 `InvalidSignature` —— 看起来像"签名坏了"，实际是**证书错配**。
      这四个公共 TSA 实测都不返回内嵌证书（忽略 certReq），证书必须外部提供。

    解析顺序：
      1. 显式 DGTF_RFC3161_CERT / DGTF_RFC3161_CA
      2. dgtf_memory/tsa_certs/<host>_tsa.pem / <host>_ca.pem
      3. 仅 freetsa.org 允许在线补下载（其余 TSA 不猜 URL，缺就明确 None）
      4. 都没有 ⇒ 返回 (None, None)，让 verify_token 报 missing_tsa_certificate
         （比拿错证书验出 InvalidSignature 诚实）
    """
    from pathlib import Path as _P
    from urllib.parse import urlparse as _urlparse
    host = (_urlparse(str(url or "")).hostname or "").strip().lower()
    base = _P("dgtf_memory/tsa_certs")
    _env_cert = os.environ.get("DGTF_RFC3161_CERT")
    _env_ca = os.environ.get("DGTF_RFC3161_CA")
    if _env_cert or _env_ca:
        cert = _P(_env_cert or base / "tsa.pem")
        ca = _P(_env_ca or base / "ca.pem")
    else:
        # 文件名两种约定都认：`<host 下划线化>_tsa.pem`（精确）与
        # `<host 第一段>_tsa.pem`（如 freetsa_tsa.pem，历史文件名）。
        _stems = [s for s in (host.replace(".", "_"),
                              host.split(".")[0]) if s]
        cert = ca = None
        for _s in _stems:
            _c = base / (_s + "_tsa.pem")
            _a = base / (_s + "_ca.pem")
            if _c.is_file():
                cert, ca = _c, _a
                break
        if cert is None:
            cert = base / (_stems[0] + "_tsa.pem")
            ca = base / (_stems[0] + "_ca.pem")
    cert_b = cert.read_bytes() if cert.is_file() else None
    ca_b = ca.read_bytes() if ca.is_file() else None
    if cert_b is None and "freetsa.org" in host:
        try:
            import urllib.request as _u
            cert.parent.mkdir(parents=True, exist_ok=True)
            cert.write_bytes(_u.urlopen("https://freetsa.org/files/tsa.crt", timeout=20).read())
            ca.write_bytes(_u.urlopen("https://freetsa.org/files/cacert.pem", timeout=20).read())
            cert_b, ca_b = cert.read_bytes(), ca.read_bytes()
        except Exception:
            pass
    return cert_b, ca_b


class RFC3161Provider(TimestampProvider):
    name = "rfc3161"
    trusted = True

    def __init__(self, tsa_url: str = ""):
        self.tsa_url = str(tsa_url or os.environ.get("DGTF_RFC3161_URL")
                           or "https://freetsa.org/tsr").strip()

    def request(self, record_hash: str) -> dict:
        from rfc3161ng import RemoteTimestamper
        from urllib.parse import urlparse
        import socket
        u = urlparse(self.tsa_url)
        host = u.hostname or ""
        port = u.port or (443 if u.scheme == "https" else 80)
        try:
            socket.create_connection((host, port), timeout=2.0).close()
        except OSError as e:
            raise RuntimeError("tsa_network_unreachable: %s" % e)
        raw = str(record_hash).encode("utf-8")
        last = None
        for attempt in range(2):
            try:
                stamper = RemoteTimestamper(self.tsa_url, hashname="sha256",
                                            include_tsa_certificate=True,
                                            timeout=8 + attempt * 4)
                token = stamper(raw)
                from dgtf_v2.rfc3161_verify import verify_token
                cert_pem, ca_pem = _rfc3161_certs(self.tsa_url)
                v = verify_token(token, raw, cert_pem=cert_pem, ca_pem=ca_pem)
                import base64 as _b64
                return {"status": "rfc3161_verified" if v.get("chain_ok") else "rfc3161_chain_untrusted",
                        "trusted": bool(v.get("chain_ok")),
                        "trust_scope": "public-tsa", "provider": "rfc3161",
                        "hash": str(record_hash), "timestamp_utc": v.get("timestamp_utc"),
                        "tsa_url": self.tsa_url,
                        "tsa_cert_sha256": v.get("tsa_cert_sha256"),
                        "chain_ok": v.get("chain_ok"), "chain_reason": v.get("chain_reason"),
                        "note": "公共 RFC3161 TSA；token 签名/摘要已验证；证书链按本地CA校验",
                        "token": _b64.b64encode(token).decode("ascii")}
            except Exception as e:  # noqa: BLE001
                last = e
        raise RuntimeError("rfc3161_request_failed: %s: %s" % (type(last).__name__, last))


def _rfc3161_time(token: bytes) -> str:
    try:
        from rfc3161ng.api import get_timestamp
        return get_timestamp(token, naive=False).isoformat()
    except Exception as e:  # noqa: BLE001
        return "unknown: %s" % e


class OpenTimestampsProvider(TimestampProvider):
    name = "opentimestamps"
    trusted = False

    def request(self, record_hash: str) -> dict:
        import io, base64 as _b64
        from opentimestamps.core.timestamp import DetachedTimestampFile, OpSHA256
        from opentimestamps.core.serialize import BytesSerializationContext
        from opentimestamps.calendar import RemoteCalendar, DEFAULT_AGGREGATORS
        raw = str(record_hash).encode("utf-8")
        det = DetachedTimestampFile.from_fd(OpSHA256(), io.BytesIO(raw))
        used = []
        errs = []
        for url in DEFAULT_AGGREGATORS:
            try:
                ts = RemoteCalendar(url).submit(det.timestamp.msg, timeout=8)
                det.timestamp.merge(ts)
                used.append(url)
                break
            except Exception as e:  # noqa: BLE001
                errs.append("%s: %s" % (url, type(e).__name__))
        if not used:
            raise RuntimeError("ots_calendar_failed: " + "; ".join(errs[-2:]))
        ctx = BytesSerializationContext(); det.serialize(ctx)
        proof = ctx.getbytes()
        return {"status": "ots_pending", "trusted": False,
                "trust_scope": "opentimestamps_pending", "provider": "opentimestamps",
                "hash": str(record_hash), "timestamp_utc": None,
                "note": "OpenTimestamps 已提交日历，等待 Bitcoin 确认；未确认前不视为可信",
                "calendars": used, "token": _b64.b64encode(proof).decode("ascii")}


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
    cfg = load_config()
    provider = provider or cfg.get("provider") or "mock"
    tsa_url = tsa_url or cfg.get("tsa_url") or ""
    if not str(record_hash or "").strip():
        return {"status": "failed", "trusted": False, "error": "empty_hash"}
    primary = {}
    try:
        primary = _provider(provider, tsa_url).request(str(record_hash))
    except NotImplementedError as e:
        primary = {"status": "not_configured", "trusted": False,
                   "provider": str(provider), "error": str(e)}
    except Exception as e:  # noqa: BLE001
        primary = {"status": "failed", "trusted": False, "provider": str(provider),
                   "error": f"{type(e).__name__}: {e}"}
    if primary.get("trusted") and primary.get("status") in ("rfc3161_verified", "lan_verified", "mock_verified"):
        return primary
    fb = cfg.get("fallback") or {}
    if (str(provider).lower() == "rfc3161"
            and str(fb.get("provider") or "").lower() == "lan"
            and str(fb.get("tsa_url") or "").strip()):
        try:
            lan = LANTSAProvider(str(fb.get("tsa_url"))).request(str(record_hash))
            lan["fallback_from"] = str(provider)
            lan["fallback_reason"] = str(primary.get("error") or primary.get("status") or "primary_untrusted")
            return lan
        except Exception as e:  # noqa: BLE001
            primary["fallback_error"] = f"{type(e).__name__}: {e}"
    return primary


def verify(record_hash: str, info: dict) -> dict:
    info = info if isinstance(info, dict) else {}
    if info.get("provider") == "rfc3161":
        try:
            token = base64.b64decode(info.get("token") or "")
            from dgtf_v2.rfc3161_verify import verify_token
            cert_pem, ca_pem = _rfc3161_certs(str(info.get("tsa_url") or ""))
            v = verify_token(token, str(record_hash).encode("utf-8"),
                             cert_pem=cert_pem, ca_pem=ca_pem)
            return {"ok": True, "trusted": bool(v.get("chain_ok")),
                    "trust_scope": "public-tsa", "provider": "rfc3161",
                    "timestamp_utc": v.get("timestamp_utc"),
                    "chain_ok": v.get("chain_ok"), "chain_reason": v.get("chain_reason"),
                    "tsa_url": info.get("tsa_url")}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "trusted": False, "error": str(e)}
    if info.get("provider") == "opentimestamps":
        try:
            import io
            from opentimestamps.core.timestamp import DetachedTimestampFile, OpSHA256
            from opentimestamps.core.serialize import BytesDeserializationContext
            proof = base64.b64decode(info.get("token") or "")
            det = DetachedTimestampFile.deserialize(BytesDeserializationContext(proof))
            digest = OpSHA256().hash_fd(io.BytesIO(str(record_hash).encode("utf-8")))
            ok = bytes(det.timestamp.msg) == bytes(digest)
            return {"ok": bool(ok), "trusted": False,
                    "trust_scope": "opentimestamps_pending",
                    "provider": "opentimestamps", "status": "ots_pending" if ok else "ots_invalid"}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "trusted": False, "error": str(e)}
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
