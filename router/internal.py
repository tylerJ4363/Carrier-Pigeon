from flask import Blueprint

from server.app import body


def routes(store):
    api = Blueprint("internal", __name__)

    @api.post("/sync")
    def sync():
        return store.store(body())

    return api
