import base64
import secrets
import uuid

from keys.key_pool import limits


def generate(data):
    allowed = {"number", "size", "additional_slave_SAE_IDs",
               "extension_mandatory", "extension_optional"}
    if data.keys() - allowed:
        raise ValueError("Unknown key request parameter")
    if data.get("additional_slave_SAE_IDs", []) != []:
        raise ValueError("Key multicast is unsupported")
    for name in ("extension_mandatory", "extension_optional"):
        extensions = data.get(name, [])
        if not isinstance(extensions, list) or not all(isinstance(x, dict) for x in extensions):
            raise ValueError("Expected an array of extension objects")
    if data.get("extension_mandatory"):
        raise ValueError("not all extension_mandatory parameters are supported")
    number = data.get("number", 1)
    size = data.get("size", limits["key_size"])
    if type(number) is not int or not 1 <= number <= limits["max_key_per_request"]:
        raise ValueError("Request 1 to 128 keys")
    if type(size) is int and size % 8:
        raise ValueError("size shall be a multiple of 8")
    if type(size) is not int or not limits["min_key_size"] <= size <= limits["max_key_size"]:
        raise ValueError("Size must be a multiple of 8 between 32 and 1024 bits")
    keys = [{"key_ID": str(uuid.uuid4()),
             "key": base64.b64encode(secrets.token_bytes(size // 8)).decode()}
            for _ in range(number)]
    return keys
