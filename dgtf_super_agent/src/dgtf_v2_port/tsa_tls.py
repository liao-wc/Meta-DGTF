# -*- coding: utf-8 -*-
"""LAN TSA 自签 TLS 证书与客户端上下文。"""
from __future__ import annotations
import datetime, ipaddress, os, ssl
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CERT = Path(os.environ.get("DGTF_TSA_TLS_CERT") or ROOT / "dgtf_memory" / "tsa_tls" / "tsa.pem")
KEY = Path(os.environ.get("DGTF_TSA_TLS_KEY") or ROOT / "dgtf_memory" / "tsa_tls" / "tsa.key")


def ensure_cert(cert=None, key=None):
    cert = Path(cert or CERT); key = Path(key or KEY)
    if cert.is_file() and key.is_file():
        return cert, key
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    cert.parent.mkdir(parents=True, exist_ok=True)
    pk = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "dgtf-lan-tsa")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert_obj = (x509.CertificateBuilder()
                .subject_name(name).issuer_name(name)
                .public_key(pk.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(now - datetime.timedelta(days=1))
                .not_valid_after(now + datetime.timedelta(days=3650))
                .add_extension(x509.SubjectAlternativeName([
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                ]), critical=False)
                .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
                .sign(pk, hashes.SHA256()))
    key.write_bytes(pk.private_bytes(serialization.Encoding.PEM,
                                     serialization.PrivateFormat.PKCS8,
                                     serialization.NoEncryption()))
    cert.write_bytes(cert_obj.public_bytes(serialization.Encoding.PEM))
    try: os.chmod(key, 0o600)
    except Exception: pass
    return cert, key


def server_context():
    cert, key = ensure_cert()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(str(cert), str(key))
    return ctx


def client_context():
    cert, _ = ensure_cert()
    ctx = ssl.create_default_context(cafile=str(cert))
    ctx.check_hostname = True
    return ctx
