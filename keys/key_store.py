import base64
import threading
import uuid

from keys.key_pool import limits


class KeyStore:
    """Bob's pending keys, shared by the local and sync listeners."""

    def __init__(self):
        self.pending = {}
        self.lock = threading.Lock()

    def store(self, data):
        keys = data.get("keys")
        if not isinstance(keys, list) or not 1 <= len(keys) <= limits["max_key_per_request"]:
            raise ValueError("Invalid batch")
        batch = {}
        for item in keys:
            if not isinstance(item, dict) or set(item) != {"key_ID", "key"}:
                raise ValueError("Invalid key")
            uid, value = item["key_ID"], item["key"]
            if not isinstance(uid, str) or str(uuid.UUID(uid)) != uid or uid in batch:
                raise ValueError("Invalid or duplicate key ID")
            if not isinstance(value, str) or not 4 <= len(base64.b64decode(value, validate=True)) <= 128:
                raise ValueError("Invalid key size")
            batch[uid] = item
        with self.lock:
            if self.pending.keys() & batch.keys() or len(self.pending) + len(batch) > limits["max_key_count"]:
                raise ValueError("Duplicate ID or store full")
            self.pending.update(batch)
        return {"stored": len(batch)}

    def redeem(self, data):
        items = data.get("key_IDs")
        if not isinstance(items, list) or not 1 <= len(items) <= limits["max_key_per_request"]:
            raise ValueError("Supply 1 to 128 key_IDs")
        if data.keys() - {"key_IDs", "key_IDs_extension"} or not isinstance(data.get("key_IDs_extension", {}), dict):
            raise ValueError("Invalid key IDs container")
        ids = []
        for item in items:
            if (not isinstance(item, dict) or item.keys() - {"key_ID", "key_ID_extension"}
                    or not isinstance(item.get("key_ID_extension", {}), dict)
                    or not isinstance(item.get("key_ID"), str)):
                raise ValueError("Invalid key ID object")
            uid = str(uuid.UUID(item["key_ID"]))
            if item["key_ID"].lower() != uid or uid in ids:
                raise ValueError("Invalid or duplicate key ID")
            ids.append(uid)
        with self.lock:
            if any(uid not in self.pending for uid in ids):
                raise ValueError("one or more keys specified are not found on KME")
            return {"keys": [self.pending.pop(i) for i in ids]}
