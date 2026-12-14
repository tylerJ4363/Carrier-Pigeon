"""Ordered, in-memory AES-GCM exchanges for one Alice/Bob pair."""
import base64
import json
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAX_BYTES = 32768


class Session:
    def __init__(self, keys, role, limit=100, lifetime=300):
        if not 1 <= limit <= 2**32 or not 1 <= lifetime <= 86400:
            raise ValueError("Invalid session limits")
        first, second = keys
        self.ids = [first["key_ID"], second["key_ID"]]
        material = [base64.b64decode(k["key"], validate=True) for k in keys]
        if (self.ids[0] == self.ids[1] or material[0] == material[1]
                or any(len(k) != 32 for k in material)):
            raise ValueError("Expected two distinct 256-bit keys")
        self.tx = 0 if role == "alice" else 1
        self.ciphers = [AESGCM(k) for k in material]
        self.sent = self.received = 0
        self.limit = limit
        self.deadline = time.monotonic() + lifetime

    def expired(self):
        return time.monotonic() >= self.deadline or self.sent >= self.limit

    def aad(self, direction):
        return json.dumps(["carrier-pigeon-v1", self.ids, direction],
                          separators=(",", ":")).encode()

    def seal(self, message):
        raw = message.encode("utf-8")
        if len(raw) > MAX_BYTES or self.sent >= self.limit:
            raise ValueError("Message or session limit exceeded")
        seq = self.sent
        self.sent += 1
        encrypted = self.ciphers[self.tx].encrypt(
            seq.to_bytes(12, "big"), raw, self.aad(self.tx))
        return {"key_ID": self.ids[self.tx], "sequence": seq,
                "ciphertext": base64.b64encode(encrypted).decode()}

    def open(self, packet):
        rx = 1 - self.tx
        seq = packet.get("sequence")
        if (set(packet) != {"key_ID", "sequence", "ciphertext"}
                or packet["key_ID"] != self.ids[rx] or type(seq) is not int
                or seq != self.received or seq >= self.limit
                or not isinstance(packet["ciphertext"], str)):
            raise ValueError("Unexpected key or sequence")
        encrypted = base64.b64decode(packet["ciphertext"], validate=True)
        if len(encrypted) > MAX_BYTES + 16:
            raise ValueError("Message too large")
        try:
            raw = self.ciphers[rx].decrypt(
                seq.to_bytes(12, "big"), encrypted, self.aad(rx))
        except InvalidTag:
            raise ValueError("Message authentication failed") from None
        self.received += 1
        return raw.decode("utf-8")
