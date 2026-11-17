# -*- coding: utf-8 -*-
"""RFC3161 token 校验（兼容 cryptography 新版 ECDSA verify 签名 API）。"""
from __future__ import annotations
from datetime import datetime, timezone


def _hash_from_oid(oid):
    from rfc3161ng import oid_to_hash
    name = oid_to_hash.get(oid)
    if not name:
        raise ValueError("unsupported_hash")
    import hashlib
    return name, getattr(hashlib, name)


def _verify_pub(pub, sig, data, hash_alg):
    from cryptography.hazmat.primitives.asymmetric import padding, ec, rsa, ed25519
    if isinstance(pub, rsa.RSAPublicKey):
        pub.verify(sig, data, padding.PKCS1v15(), hash_alg)
    elif isinstance(pub, ec.EllipticCurvePublicKey):
        pub.verify(sig, data, ec.ECDSA(hash_alg))
    elif isinstance(pub, ed25519.Ed25519PublicKey):
        pub.verify(sig, data)
    else:
        raise ValueError("unsupported_public_key")


def _load_cert(data):
    from cryptography import x509
    if not data:
        return None
    if b"-----BEGIN CERTIFICATE-----" in data:
        return x509.load_pem_x509_certificate(data)
    return x509.load_der_x509_certificate(data)


def _extract_embedded_cert(signed_data):
    try:
        from pyasn1.codec.der import encoder
        c = signed_data["certificates"][0][0]
        return encoder.encode(c)
    except Exception:
        return None


def _verify_cert_chain(cert, ca_pem):
    ca = _load_cert(ca_pem)
    if ca is None:
        return False, "no_ca"
    try:
        now = datetime.now(timezone.utc)
        if cert.not_valid_before_utc > now or cert.not_valid_after_utc < now:
            return False, "cert_time_invalid"
        if ca.subject != cert.issuer:
            return False, "issuer_mismatch"
        from cryptography.hazmat.primitives.asymmetric import rsa, ec
        pub = ca.public_key()
        h = cert.signature_hash_algorithm
        if isinstance(pub, rsa.RSAPublicKey):
            from cryptography.hazmat.primitives.asymmetric import padding
            pub.verify(cert.signature, cert.tbs_certificate_bytes, padding.PKCS1v15(), h)
        elif isinstance(pub, ec.EllipticCurvePublicKey):
            from cryptography.hazmat.primitives.asymmetric import ec as _ec
            pub.verify(cert.signature, cert.tbs_certificate_bytes, _ec.ECDSA(h))
        else:
            return False, "unsupported_ca_key"
        return True, "ok"
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)


def verify_token(token, raw, cert_pem=None, ca_pem=None):
    from rfc3161ng import TimeStampToken, get_hash_oid, id_ct_TSTInfo
    from pyasn1.codec.der import decoder, encoder
    from pyasn1.type import univ
    import hashlib

    tst, substrate = decoder.decode(token, asn1Spec=TimeStampToken())
    if substrate:
        raise ValueError("extra_data_after_token")
    signed_data = tst.content
    cert_bytes = cert_pem or _extract_embedded_cert(signed_data)
    cert = _load_cert(cert_bytes)
    if cert is None:
        raise ValueError("missing_tsa_certificate")
    info = tst.tst_info
    hash_name = None
    for h in ("sha1", "sha256", "sha384", "sha512"):
        if h in ("sha1", "sha256", "sha384", "sha512"):
            try:
                if info.message_imprint.hash_algorithm[0] == get_hash_oid(h):
                    hash_name = h
                    break
            except Exception:
                pass
    if not hash_name:
        raise ValueError("unsupported_imprint_hash")
    digest = hashlib.new(hash_name, bytes(raw)).digest()
    if bytes(info.message_imprint.hashed_message) != digest:
        raise ValueError("message_imprint_mismatch")
    signer = signed_data["signerInfos"][0]
    content = bytes(decoder.decode(bytes(signed_data["contentInfo"]["content"]),
                                   asn1Spec=univ.OctetString())[0])
    to_verify = content
    if len(signer["authenticatedAttributes"]):
        attrs = signer["authenticatedAttributes"]
        md_oid = univ.ObjectIdentifier((1, 2, 840, 113549, 1, 9, 4))
        signed_digest = None
        for a in attrs:
            if a[0] == md_oid:
                signed_digest = bytes(decoder.decode(bytes(a[1][0]),
                                                     asn1Spec=univ.OctetString())[0])
                break
        if signed_digest is None:
            raise ValueError("missing_signed_digest")
        signer_hash_name, signer_hash = _hash_from_oid(signer["digestAlgorithm"]["algorithm"])
        if hashlib.new(signer_hash_name, content).digest() != signed_digest:
            raise ValueError("content_digest_mismatch")
        s = univ.SetOf()
        for i, x in enumerate(attrs):
            s.setComponentByPosition(i, x)
        to_verify = encoder.encode(s)
    else:
        signer_hash_name, _ = _hash_from_oid(signer["digestAlgorithm"]["algorithm"])
    signature = bytes(signer["encryptedDigest"])
    from cryptography.hazmat.primitives import hashes as _hashes
    _verify_pub(cert.public_key(), signature, to_verify,
                getattr(_hashes, signer_hash_name.upper())())
    chain_ok, chain_reason = _verify_cert_chain(cert, ca_pem)
    try:
        from rfc3161ng.api import get_timestamp
        ts = get_timestamp(token, naive=False).isoformat()
    except Exception:
        ts = str(info["genTime"])
    import hashlib as _h
    return {"ok": True, "timestamp_utc": ts,
            "tsa_cert_sha256": _h.sha256(cert_bytes).hexdigest(),
            "chain_ok": chain_ok, "chain_reason": chain_reason,
            "signer_cert": cert.subject.rfc4514_string()}
