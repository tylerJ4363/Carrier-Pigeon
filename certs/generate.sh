#!/bin/sh
set -eu
case "${1:-}" in
  alice|bob) role=$1 ;;
  *) echo "Usage: sh certs/generate.sh alice|bob" >&2; exit 1 ;;
esac
cd "$(dirname "$0")"
umask 077
mkdir "$role"
cd "$role"
for name in "$role" "$role-kme"; do
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes \
    -keyout "$name.key.pem" -out "$name.crt.pem" -days 365 -subj "/CN=$name" \
    -addext basicConstraints=critical,CA:FALSE \
    -addext keyUsage=critical,digitalSignature \
    -addext extendedKeyUsage=serverAuth,clientAuth \
    -addext "subjectAltName=DNS:$name"
done
