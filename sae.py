import argparse
import json
import os
import threading

from server.app import Server, body, create_app
from server.tls import ROLE, PEER
from session import Session
from transport import request

app = create_app("sae")
lock = threading.Lock()
active = None
limit = int(os.getenv("SESSION_MESSAGES", "100"))
lifetime = int(os.getenv("SESSION_SECONDS", "300"))
if not 1 <= limit <= 2**32 or not 1 <= lifetime <= 86400:
    raise SystemExit("Invalid SESSION_MESSAGES or SESSION_SECONDS")


def local(action, data=None):
    return request("127.0.0.1", os.getenv("KME_PORT", "8010"), ROLE,
                   ROLE + "-kme", f"/api/v1/keys/{PEER}/{action}", data)


def remote(path, data):
    return request(os.environ["BOB_HOST"], os.getenv("SAE_PORT", "8020"),
                   "alice", "bob", path, data)


@app.post("/ids")
def receive():
    global active
    data = body()
    ids = data.get("key_IDs")
    if (set(data) != {"key_IDs"} or not isinstance(ids, list) or len(ids) != 2
            or any(not isinstance(i, dict) or set(i) != {"key_ID"} for i in ids)):
        raise ValueError("Expected two directional key IDs")
    with lock:
        keys = local("dec_keys", data)["keys"]
        active = Session(keys, "bob", limit, lifetime)
        return {"received": 2}


@app.post("/message")
def receive_message():
    global active
    packet = body()
    with lock:
        if active is None or active.expired():
            active = None
            raise ValueError("Session expired")
        message = active.open(packet)
        print("Alice sent", json.dumps(message), flush=True)
        reply = active.seal(os.getenv("BOB_REPLY", "Received"))
        if active.expired():
            active = None
        return reply


@app.post("/close")
def close():
    global active
    data = body()
    with lock:
        if active and data.get("key_ID") == active.ids[0]:
            active = None
        return {"closed": True}


class Conversation:
    """Single sender with one outstanding request at a time."""

    def __init__(self):
        self.session = None

    def send(self, message):
        if self.session is None or self.session.expired():
            keys = local("enc_keys", {"number": 2, "size": 256})["keys"]
            session = Session(keys, "alice", limit, lifetime)
            ids = [{"key_ID": uid} for uid in session.ids]
            if remote("/ids", {"key_IDs": ids}).get("received") != 2:
                raise RuntimeError("Session setup failed")
            self.session = session
        try:
            packet = self.session.seal(message)
            return self.session.open(remote("/message", packet))
        except Exception:
            # Delivery may be ambiguous. Never retry under the same keys.
            self.session = None
            raise

    def close(self):
        if self.session:
            session, self.session = self.session, None
            remote("/close", {"key_ID": session.ids[0]})


if __name__ == "__main__":
    if ROLE == "bob":
        with Server(os.getenv("SAE_HOST", "0.0.0.0"), os.getenv("SAE_PORT", "8020"),
                    "bob", "alice", app) as server:
            server.serve_forever()
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("messages", nargs="*")
        parser.add_argument("--interactive", action="store_true")
        args = parser.parse_args()
        chat = Conversation()
        try:
            for text in args.messages or ([] if args.interactive else ["Hello Bob"]):
                print("Bob replied", json.dumps(chat.send(text)))
            if args.interactive:
                while True:
                    text = input("Alice> ")
                    if text == "/quit":
                        break
                    print("Bob replied", json.dumps(chat.send(text)))
        except (EOFError, KeyboardInterrupt):
            pass
        finally:
            chat.close()
