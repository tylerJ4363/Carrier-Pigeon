import os
import threading
from contextlib import ExitStack

from keys.key_store import KeyStore
from router import external, internal
from server.app import Server, create_app
from server.tls import ROLE


def main():
    host = os.getenv("HOST", "127.0.0.1")
    store = KeyStore()
    local = create_app("kme")
    local.register_blueprint(external.routes(store))

    with ExitStack() as stack:
        if ROLE == "bob":
            sync = create_app("sync")
            sync.register_blueprint(internal.routes(store))
            receiver = stack.enter_context(Server(
                host, os.getenv("SYNC_PORT", "8011"), "bob-kme", "alice-kme", sync))
            threading.Thread(target=receiver.serve_forever, daemon=True).start()
            stack.callback(receiver.shutdown)
        elif not os.getenv("BOB_HOST"):
            raise SystemExit("Set BOB_HOST to Bob's address")

        server = stack.enter_context(Server(
            host, os.getenv("KME_PORT", "8010"), ROLE + "-kme", ROLE, local))
        server.serve_forever()


if __name__ == "__main__":
    main()
