from urllib.parse import parse_qsl

from flask import Blueprint, request

from keys.key_generator import generate
from keys.key_pool import status
from network.synchronization import synchronize
from server.app import body
from server.security import authorize


def query():
    pairs = parse_qsl(request.query_string.decode("ascii"), strict_parsing=True,
                      keep_blank_values=True, max_num_fields=2, errors="strict")
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate query parameter")
    return dict(pairs)


def routes(store):
    api = Blueprint("external", __name__, url_prefix="/api/v1/keys")

    @api.get("/<slave_sae_id>/status")
    def get_status(slave_sae_id):
        authorize(slave_sae_id, "alice")
        if request.query_string:
            raise ValueError("Status requires GET without parameters")
        return status()

    @api.route("/<slave_sae_id>/enc_keys", methods=["GET", "POST"])
    def get_key(slave_sae_id):
        authorize(slave_sae_id, "alice")
        if request.method == "GET":
            params = query()
            if params.keys() - {"size", "number"} or any(
                    not v.isascii() or not v.isdecimal() for v in params.values()):
                raise ValueError("Expected number and/or size")
            data = {k: int(v) for k, v in params.items()}
        else:
            data = body()
        keys = generate(data)
        synchronize(keys)
        return {"keys": keys}

    @api.route("/<master_sae_id>/dec_keys", methods=["GET", "POST"])
    def get_key_with_ids(master_sae_id):
        authorize(master_sae_id, "bob")
        if request.method == "GET":
            params = query()
            if set(params) != {"key_ID"}:
                raise ValueError("GET requires one key_ID")
            data = {"key_IDs": [params]}
        else:
            data = body()
        return store.redeem(data)

    return api
