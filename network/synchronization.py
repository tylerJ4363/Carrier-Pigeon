import os

from transport import request


def synchronize(keys):
    ack = request(os.environ["BOB_HOST"], os.getenv("SYNC_PORT", "8011"),
                  "alice-kme", "bob-kme", "/sync", {"keys": keys})
    if ack.get("stored") != len(keys):
        raise RuntimeError("Incomplete sync")
