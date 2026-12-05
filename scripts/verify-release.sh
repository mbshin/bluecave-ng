#!/bin/sh
# Verify a Blue Cave NG release before flashing it (see docs/SIGNING.md).
#
#   scripts/verify-release.sh <image.trx>
#
# Expects SHA256SUMS and SHA256SUMS.sig from the same release next to the
# image (override with SUMS=/path/to/SHA256SUMS). Checks:
#   1. SHA256SUMS.sig is a valid Ed25519 signature of SHA256SUMS made with the
#      release key (keys/release.pub, override with PUB=/path/to/release.pub)
#   2. the image's SHA-256 matches its line in SHA256SUMS
# Exit 0 only if both pass. Needs OpenSSL >= 3.0 (macOS: brew install openssl@3;
# the system LibreSSL can't do Ed25519). Override the binary with OPENSSL=...
set -eu

die() { echo "FAIL: $*" >&2; exit 1; }
[ $# -eq 1 ] || { sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
TRX=$1
[ -f "$TRX" ] || die "image not found: $TRX"
HERE=$(cd "$(dirname "$0")" && pwd)
PUB=${PUB:-$HERE/../keys/release.pub}
SUMS=${SUMS:-$(dirname "$TRX")/SHA256SUMS}
SIG=${SIG:-$SUMS.sig}
[ -f "$PUB" ] || die "no public key at $PUB (signing not set up yet, see docs/SIGNING.md)"
[ -f "$SUMS" ] || die "no SHA256SUMS at $SUMS (download it from the same release)"
[ -f "$SIG" ] || die "no signature at $SIG (unsigned release, or download SHA256SUMS.sig from the same release)"

# an openssl that loads Ed25519 keys and has pkeyutl -rawin: OpenSSL >= 3.0
# (1.1.1 lacks -rawin, macOS LibreSSL 3.3 lacks Ed25519)
OSSL=""
for o in ${OPENSSL:-} openssl /opt/homebrew/opt/openssl@3/bin/openssl /usr/local/opt/openssl@3/bin/openssl; do
  if command -v "$o" >/dev/null 2>&1 && "$o" pkey -pubin -in "$PUB" -noout >/dev/null 2>&1 \
     && "$o" pkeyutl -help 2>&1 | grep -q -- -rawin; then OSSL=$o; break; fi
done
[ -n "$OSSL" ] || die "no OpenSSL 3 found (macOS: brew install openssl@3; Linux: OpenSSL 3.0 or later)"

echo "public key: $PUB (SHA-256 of key: $("$OSSL" pkey -pubin -in "$PUB" -outform DER | "$OSSL" dgst -sha256 -r | cut -c1-64))"
"$OSSL" pkeyutl -verify -pubin -inkey "$PUB" -rawin -in "$SUMS" -sigfile "$SIG" >/dev/null 2>&1 \
  || die "signature of $SUMS does NOT verify with $PUB. Do not flash."
echo "signature:  OK ($(basename "$SIG") over $(basename "$SUMS"))"

NAME=$(basename "$TRX")
WANT=$(awk -v n="$NAME" '($2 == n || $2 == "*" n) { print $1 }' "$SUMS")
[ -n "$WANT" ] || die "$NAME is not listed in $SUMS (renamed, or from another release?)"
[ "$(printf '%s\n' "$WANT" | wc -l)" -eq 1 ] || die "$NAME is listed more than once in $SUMS"
GOT=$("$OSSL" dgst -sha256 -r "$TRX" | cut -c1-64)
[ "$GOT" = "$WANT" ] || die "SHA-256 of $NAME is $GOT, SHA256SUMS says $WANT. Do not flash."
echo "image:      OK ($NAME sha256 $GOT)"
