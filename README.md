# Carrier-Pigeon

Run this repo on both machines. Each host runs a KME in Docker and a Python
SAE on the host. The SAEs exchange AES-256-GCM messages over mutual TLS.

```text
Alice's machine                         Bob's machine
Alice SAE ◄── IDs and messages (8020) ─► Bob SAE
    │                                      │
    │ enc_keys (localhost:8010)            │ dec_keys (localhost:8010)
    ▼                                      ▼
Alice KME ─────── key sync (8011) ────► Bob KME
```

This is a simulator. Alice's KME generates random bytes and sends them to
Bob's KME over mutual TLS. It waits for confirmation before returning the
keys to Alice. Alice sends two key IDs to Bob, who retrieves both keys from his local KME.
This simulator has no physical QKD link.

## Code layout

`app.py` starts the KME. Flask routes in `router/external.py` handle the
local SAE API. Bob's separate sync listener registers only `router/internal.py`.
The `keys/` package handles generation, supply limits and one-time storage.
`network/synchronization.py` handles KME delivery. The HTTPS client lives in
`transport.py` and `server/` contains Flask setup, authorization and TLS.
`sae.py` runs the demo client or receiver.

## Pair two fresh checkouts

Install Docker with Compose, Python 3.10+ and OpenSSL. Run commands from
the repo root. On each host install the SAE and test dependencies once.
Activate the virtual environment in each new shell. Docker installs its
own copy of the dependencies when building the KME.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

On Alice's machine run `sh certs/generate.sh alice`. On Bob's
machine run `sh certs/generate.sh bob`. Each command creates two identities
and refuses to overwrite an existing role directory.

Exchange only these public certificates over a trusted channel. Verify their
SHA-256 fingerprints with each other before starting the services.

| Copy from | Destination directory on the other machine |
| --- | --- |
| Alice's `certs/alice/alice.crt.pem` and `certs/alice/alice-kme.crt.pem` | Bob's `certs/bob/` |
| Bob's `certs/bob/bob.crt.pem` and `certs/bob/bob-kme.crt.pem` | Alice's `certs/alice/` |

Keep every `*.key.pem` on its originating host. Each connection trusts the
specific peer certificate for that channel. Certificates expire after 365
days. To rotate, stop the services, move the role directory aside, regenerate
and repeat pairing.

## Start Bob first

Allow TCP 8011 and 8020 from Alice on Bob's network. Both listeners bind
all interfaces by default. The local KME API binds only to host loopback.

```sh
docker compose --profile bob up --build -d
ROLE=bob python3 sae.py
```

Leave Bob's SAE running. It contacts Bob's local KME when IDs arrive.

## Send from Alice

Replace the example address with Bob's IP or DNS name reachable from both
Alice's host and Docker container.

```sh
export BOB_HOST=192.0.2.10
docker compose --profile alice up --build -d
ROLE=alice python3 sae.py --interactive
```

Type a message and press Enter. Bob prints the plaintext locally and sends
an encrypted automatic reply (default `Received`, configurable with
`BOB_REPLY` on Bob). Type `/quit` to close. Running without arguments sends
one greeting. For a short rotation demo, use this command on Alice.

```sh
SESSION_MESSAGES=2 ROLE=alice python3 sae.py "one" "two" "three"
```

The third exchange uses a fresh key pair. `session.py` uses separate
256-bit keys for requests and replies, with independent 96-bit counter
nonces. Both key IDs and direction are authenticated. Each receiver accepts
only the next sequence number. Each message is limited to 32 KiB of UTF-8.

Alice rotates both keys before the next send after 100 exchanges or 300
seconds, whichever comes first. Set `SESSION_MESSAGES` and `SESSION_SECONDS`
on both hosts for matching limits. Bob checks expiry on incoming messages.
One conversation runs at a time. Session state is in memory. If delivery
fails, start a new session and check whether Bob received the last message
before resending. The application does not automatically retry.

Stop Bob's listener with Ctrl+C and run `docker compose --profile bob down`
on Bob and `docker compose --profile alice down` on Alice.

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

## Test locally

Run `python3 smoke.py` with OpenSSL available. It creates temporary certificates
and runs both KMEs and Bob's SAE on loopback ports 18010, 18011, 18012 and
18020. It checks offline sync, identity isolation, ID delivery, matching key
material and one-time retrieval. Docker is optional for this test.
