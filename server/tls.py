import os
import ssl
from pathlib import Path

ROLE = os.environ["ROLE"]
if ROLE not in ("alice", "bob"):
    raise ValueError("ROLE must be alice or bob")
PEER = "bob" if ROLE == "alice" else "alice"
CERTS = Path("certs") / ROLE


def tls(identity, remote, server=False):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(CERTS / f"{identity}.crt.pem", CERTS / f"{identity}.key.pem")
    ctx.load_verify_locations(CERTS / f"{remote}.crt.pem")
    ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    ctx.verify_mode = ssl.CERT_REQUIRED
    return ctx
