# Carrier-Pigeon

Send an encrypted message from Alice to Bob and watch their applications obtain matching keys from two local key servers. Bob prints the message and sends an encrypted automatic reply.

**This is a quantum key distribution (QKD) simulator.** It uses software-generated random keys and mutual TLS in place of quantum hardware. Use it for learning and testing.

[Setup](#two-computer-setup) · [Troubleshooting](#troubleshooting) · [How it works](#how-it-works) · [ETSI API](#etsi-key-delivery-api)

## Two-computer setup

Choose one computer as **Alice** (sender) and the other as **Bob** (receiver). Install Git, Python 3.10 or newer with `venv`, OpenSSL and Docker with Docker Compose on both computers. The commands below use a shell such as Bash.

### 1. Prepare both computers

Run these commands on **each computer**. If you already have a checkout, open its project folder and skip the clone step.

```sh
git clone https://github.com/tylerJ4363/Carrier-Pigeon.git
cd Carrier-Pigeon
```

Create a virtual environment on each computer and install the Python dependencies.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Run all commands from the project folder. In each new terminal, run `. .venv/bin/activate` again.

### 2. Pair the computers once

Generate certificates for the role each computer will play.

| Computer | Run in the project folder |
| --- | --- |
| Alice | `sh certs/generate.sh alice` |
| Bob | `sh certs/generate.sh bob` |

Each command creates two identities, one for the messaging app and one for its key server. The script stops if the role folder already exists.

**Share only the four public certificates listed below. Keep every `*.key.pem` file on the computer that generated it.**

| From | Files | Copy into |
| --- | --- | --- |
| Alice’s `certs/alice/` | `alice.crt.pem` and `alice-kme.crt.pem` | Bob’s `certs/bob/` |
| Bob’s `certs/bob/` | `bob.crt.pem` and `bob-kme.crt.pem` | Alice’s `certs/alice/` |

Use a trusted transfer method. Run this on both computers and compare the SHA-256 fingerprints for each matching filename over a trusted channel.

```sh
for file in certs/*/*.crt.pem; do
  echo "$file"
  openssl x509 -in "$file" -noout -fingerprint -sha256
done
```

Certificates last 365 days. To replace them, stop the services, move the existing role folder aside, then repeat pairing.

### 3. Start Bob

Bob needs to accept TCP connections from Alice on ports **8011** and **8020**. Both listeners bind to all interfaces by default. Restrict access to Alice on your network.

```sh
docker compose --profile bob up --build -d
ROLE=bob python sae.py
```

Leave this terminal open. Bob waits here for Alice’s messages.

### 4. Start Alice

Replace `192.0.2.10` with Bob’s IP address or DNS name. Both Alice’s computer and its Docker container must be able to reach it.

```sh
export BOB_HOST=192.0.2.10
docker compose --profile alice up --build -d
ROLE=alice python sae.py --interactive
```

Type a message at the prompt and press Enter. Alice should see something like this.

```text
Alice> Hello Bob!
Bob replied "Received"
```

Bob’s terminal should show `Alice sent "Hello Bob!"`. Bob replies automatically. To customize his reply, restart his Python process with `BOB_REPLY="Got it" ROLE=bob python sae.py`.

### 5. End the conversation

| Computer | Exit the app | Stop the key server |
| --- | --- | --- |
| Alice | Type `/quit` | `docker compose --profile alice down` |
| Bob | Press Ctrl+C | `docker compose --profile bob down` |

To reconnect, repeat steps 3 and 4. You can reuse the paired certificates.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Python cannot find Flask or cryptography | Activate the virtual environment and run `python -m pip install -r requirements.txt`. |
| Certificate verification fails | Check the filenames, expiry dates and fingerprints on both machines. Use the public certificates from the current pairing. |
| Alice gets a connection error | Confirm Bob’s Python process is running and port 8020 is reachable. Check `echo "$BOB_HOST"` in Alice’s terminal. |
| Key requests return HTTP 503 | Check Bob’s key server and port 8011. Run `docker compose --profile bob logs --tail=50` on Bob. |
| A session expires or delivery fails | Start a new conversation. Check Bob’s terminal before resending because the last message may already have arrived. |

## How it works

Each machine runs a **Secure Application Entity (SAE)**, the Python messaging app, and a **Key Management Entity (KME)**, the key server in Docker.

```text
Alice’s computer                              Bob’s computer

Alice SAE  ◄──── key IDs and messages ──────► Bob SAE
    │                    8020                    │
    │ localhost:8010              localhost:8010 │
    ▼                                            ▼
Alice KME  ─────── simulated key sync ───────► Bob KME
                         8011
```

1. Alice’s app requests two 256-bit keys from her local KME.
2. Alice’s KME sends the keys to Bob’s KME and waits for confirmation.
3. Alice’s app sends Bob the key IDs. Bob uses them to retrieve the same keys from his local KME.
4. Alice encrypts messages with one key. Bob encrypts replies with the other. All three connections also use mutual TLS.

### Session limits and key rotation

By default, Alice rotates both keys before sending the next message after **100 exchanges or 300 seconds**, whichever comes first. Set `SESSION_MESSAGES` and `SESSION_SECONDS` on both hosts to use matching limits.

Carrier-Pigeon supports one conversation at a time. AES-256-GCM uses separate 96-bit nonce counters for each direction. Both key IDs and the direction are authenticated. Each receiver accepts only the next sequence number. Messages are limited to 32 KiB of UTF-8. Session state lives in memory and failed sends are never retried automatically.

## ETSI key delivery API

The local API targets clauses 5 and 6 of
[ETSI GS QKD 014 V1.1.1](https://www.etsi.org/deliver/etsi_gs/QKD/001_099/014/01.01.01_60/gs_qkd014v010101p.pdf).
This simulator uses fixed roles. Alice is the master SAE and Bob is the
slave SAE. Only Alice can initiate a key request or query master status.
The private KME sync and SAE notification protocols are simulator-specific.
The physical QKD equipment and links described in clause 4 are absent.
No independent conformance assessment has been performed.


Both machines use HTTPS on localhost port 8010 with their own SAE certificate.
The URL names the other SAE.

| Machine | Method and path | Body |
| --- | --- | --- |
| Alice | GET /api/v1/keys/bob/status | |
| Alice | POST /api/v1/keys/bob/enc_keys | `{"number":1,"size":256}` |
| Alice | GET /api/v1/keys/bob/enc_keys?number=1&size=256 | |
| Bob | GET /api/v1/keys/alice/dec_keys?key_ID=<uuid> | |
| Bob | POST /api/v1/keys/alice/dec_keys | `{"key_IDs":[{"key_ID":"<uuid>"}]}` |

Use TLS 1.2 or later and UTF-8 application/json for POST. Verify the
certificate DNS identity alice-kme or bob-kme when connecting to loopback.
GET enc_keys accepts either, both or neither of number and size. Defaults
are one 256-bit key. Request 1–128 keys of 32–1024 bits in multiples of 8.
POST dec_keys accepts multiple UUIDs. Each response key has a UUID key_ID
and Base64 key. Multicast and mandatory extensions are unsupported. Optional
extensions are ignored. Invalid requests return 400, unauthorized roles
return 401 and sync failures return 503.

Alice has no pre-generated inventory, so stored_key_count is zero even
when issuance is available. Bob stores already allocated keys in memory
until retrieval or restart. An interrupted exchange can leave an unclaimed
key on Bob. There is no automatic retry or expiry.

## Explore the code

| Start here | What it does |
| --- | --- |
| [sae.py](sae.py) and [session.py](session.py) | Send messages, encrypt replies and rotate keys |
| [app.py](app.py) and [server/](server/) | Start the KME and configure Flask, TLS and authorization |
| [router/external.py](router/external.py) | Handle local ETSI API requests |
| [network/synchronization.py](network/synchronization.py) and [router/internal.py](router/internal.py) | Transfer keys between KMEs |
| [keys/](keys/) | Generate, store and redeem keys |
| [transport.py](transport.py) | Send authenticated HTTPS requests |
| [tests/](tests/) | Test key storage, encrypted sessions and the full exchange |
