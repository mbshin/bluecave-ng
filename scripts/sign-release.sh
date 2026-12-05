#!/bin/bash
# Sign a release's SHA256SUMS with the release key (used by
# .github/workflows/release.yml; see docs/SIGNING.md).
#
#   RELEASE_SIGNING_KEY="$(cat release.key)" scripts/sign-release.sh <dir>
#
# <dir> must hold SHA256SUMS. Writes <dir>/SHA256SUMS.sig: the raw 64-byte
# Ed25519 signature of SHA256SUMS. The key (PEM, unencrypted) is read from the
# environment and handed to openssl through a pipe, so it never touches disk.
# The signature is then checked against keys/release.pub (override with PUB=),
# so a secret that doesn't match the committed public key fails the release.
set -euo pipefail
set +x

die() { echo "sign-release: $*" >&2; exit 1; }
[ $# -eq 1 ] || die "usage: RELEASE_SIGNING_KEY=... $0 <dir with SHA256SUMS>"
DIR=$1
HERE=$(cd "$(dirname "$0")" && pwd)
PUB=${PUB:-$HERE/../keys/release.pub}
OSSL=${OPENSSL:-openssl}
[ -f "$DIR/SHA256SUMS" ] || die "no $DIR/SHA256SUMS"
[ -f "$PUB" ] || die "no public key at $PUB: commit keys/release.pub first"
[ -n "${RELEASE_SIGNING_KEY:-}" ] || die "RELEASE_SIGNING_KEY is empty"

"$OSSL" pkeyutl -sign -rawin -inkey <(printf '%s\n' "$RELEASE_SIGNING_KEY") \
  -in "$DIR/SHA256SUMS" -out "$DIR/SHA256SUMS.sig" 2>/dev/null \
  || die "signing failed (is RELEASE_SIGNING_KEY an unencrypted Ed25519 PEM private key?)"
[ "$(wc -c < "$DIR/SHA256SUMS.sig")" -eq 64 ] || die "unexpected signature size"
"$OSSL" pkeyutl -verify -pubin -inkey "$PUB" -rawin -in "$DIR/SHA256SUMS" \
  -sigfile "$DIR/SHA256SUMS.sig" >/dev/null 2>&1 \
  || { rm -f "$DIR/SHA256SUMS.sig"; die "signature does not verify with $PUB: RELEASE_SIGNING_KEY doesn't match keys/release.pub"; }
echo "signed $DIR/SHA256SUMS -> SHA256SUMS.sig (verified with $(basename "$PUB"))"
