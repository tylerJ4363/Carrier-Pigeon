"""Run a two-host simulation using isolated temporary certificates."""
import base64
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def start(stack, role, port, script, ready):
    proc = subprocess.Popen([sys.executable, ROOT / script],
                            env=dict(os.environ, ROLE=role, KME_PORT=str(port)))
    stack.callback(proc.wait)
    stack.callback(proc.terminate)
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError(f"{script} failed")
        try:
            with socket.create_connection(("127.0.0.1", ready), timeout=.2):
                return
        except OSError:
            time.sleep(.05)
    raise RuntimeError("Startup timed out")


def rejected(call, expected=None):
    try:
        call()
    except (OSError, RuntimeError) as error:
        if expected and not str(error).startswith(expected):
            raise
        return
    raise AssertionError("Unexpected success")


with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
    os.chdir(tmp)
    Path("certs").mkdir()
    shutil.copy(ROOT / "certs/generate.sh", "certs")
    for role in ("alice", "bob"):
        subprocess.run(["sh", "certs/generate.sh", role], check=True)
    for role, peer in (("alice", "bob"), ("bob", "alice")):
        for name in (role, role + "-kme"):
            shutil.copy(f"certs/{role}/{name}.crt.pem", f"certs/{peer}")
    os.environ.update(ROLE="alice", HOST="127.0.0.1", BOB_HOST="127.0.0.1",
                      SAE_HOST="127.0.0.1", KME_PORT="18010", SYNC_PORT="18011",
                      SAE_PORT="18020", SESSION_MESSAGES="2", SESSION_SECONDS="300", BOB_REPLY="OK")
    from sae import local, Conversation
    import transport
    from server import tls

    start(stack, "alice", 18010, "app.py", 18010)
    rejected(lambda: local("enc_keys", {}), "503:")
    start(stack, "bob", 18012, "app.py", 18012)
    start(stack, "bob", 18012, "sae.py", 18020)
    rejected(lambda: transport.request("127.0.0.1", 18012, "alice", "bob-kme",
                                       "/api/v1/keys/alice/status"))
    rejected(lambda: transport.request("127.0.0.1", 18010, "bob", "alice-kme",
                                       "/api/v1/keys/bob/status"))
    status = local("status")
    assert status == dict(source_KME_ID="alice-kme", target_KME_ID="bob-kme",
                          master_SAE_ID="alice", slave_SAE_ID="bob", key_size=256,
                          stored_key_count=0, max_key_count=100000, max_key_per_request=128,
                          max_key_size=1024, min_key_size=32, max_SAE_ID_count=0)
    rejected(lambda: local("dec_keys", {}), "401:")
    rejected(lambda: local("enc_keys", {"size": 33}), "400: size shall be a multiple of 8")
    rejected(lambda: local("enc_keys", {"extension_mandatory": [{"route": 1}]}),
             "400: not all extension_mandatory parameters are supported")
    for params in ({"number": 129}, {"number": True}, {"size": 0},
                   {"additional_slave_SAE_IDs": ["charlie"]}):
        rejected(lambda: local("enc_keys", params), "400:")
    rejected(lambda: local("enc_keys?number=1&number=2"), "400:")
    simple = local("enc_keys")
    assert len(base64.b64decode(simple["keys"][0]["key"])) == 32
    custom = local("enc_keys?number=2&size=1024")
    assert len(custom["keys"]) == 2
    assert all(len(base64.b64decode(k["key"])) == 128 for k in custom["keys"])
    chat = Conversation()
    assert chat.send("first") == "OK"
    original = chat.session.ids
    assert chat.send("second") == "OK" and chat.session.ids == original
    assert chat.send("third") == "OK" and chat.session.ids != original
    chat.close()
    issued = local("enc_keys", {"number": 2, "extension_optional": [{"route": 1}]})
    ids = {"key_IDs": [{"key_ID": item["key_ID"]} for item in issued["keys"]]}
    tls.CERTS = Path("certs/bob")

    def bob(action, data=None):
        return transport.request("127.0.0.1", 18012, "bob", "bob-kme",
                                 "/api/v1/keys/alice/" + action, data)

    rejected(lambda: bob("enc_keys", {}), "401:")
    rejected(lambda: bob("status"), "401:")
    uid = simple["keys"][0]["key_ID"]
    rejected(lambda: bob(f"dec_keys?key_ID={uid}&key_ID={uid}"), "400:")
    assert bob(f"dec_keys?key_ID={uid}") == simple
    missing = "400: one or more keys specified are not found on KME"
    mixed = {"key_IDs": [ids["key_IDs"][0], {"key_ID": uid}]}
    rejected(lambda: bob("dec_keys", mixed), missing)
    assert bob("dec_keys", ids) == issued
    rejected(lambda: bob("dec_keys", ids), missing)
    print("Two-KME smoke test passed")
