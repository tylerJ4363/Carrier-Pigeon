from server.tls import PEER, ROLE


def authorize(peer, required_role):
    if peer != PEER or ROLE != required_role:
        raise PermissionError("Unauthorized SAE pair or role")


def verify_identity(stream, remote):
    if ("DNS", remote) not in stream.getpeercert().get("subjectAltName", ()):
        raise PermissionError("Unexpected certificate identity")
