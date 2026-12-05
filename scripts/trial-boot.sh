#!/bin/zsh
# One-shot trial boot of a custom image on the Blue Cave (see docs/FLASHING.md,
# "Manual trial boot"). Dry run unless --yes is given.
#
#   scripts/trial-boot.sh <user@node> <image.trx>          # checks only
#   scripts/trial-boot.sh <user@node> <image.trx> --yes    # write the other bank, arm, reboot
#   scripts/trial-boot.sh <user@node> --rearm --yes        # other bank already holds it: arm + reboot
#   scripts/trial-boot.sh --verify-only <image.trx>         # signature + image checks, no node contact
#
# Release images are checked first with scripts/verify-release.sh: SHA256SUMS
# and SHA256SUMS.sig from the same release must sit next to the .trx and verify
# with keys/release.pub (docs/SIGNING.md). For your own unsigned builds pass
# --unsigned to skip that check (the CRC/layout/fit checks still run).
#
# Safety:
# - the running bank stays the fallback: running B (update_chk=2) -> write A and
#   arm 3; running A (update_chk=0) -> write B and arm 1. Anything else: refuse
# - checks .trx CRC, fullimage layout and that rootfs/kernel fit the target bank
# - verifies size + SHA-256 of the upload on the node
# - after `upgrade` (which sets update_chk to the new bank permanently) it
#   immediately sets the one-shot value and reads it back; if that fails it
#   restores the running bank's value and does NOT reboot
# Any reboot or power cycle after the trial boot returns to the running bank.
set -eu
TARGET=""; TRX=""; YES=0; REARM=0; UNSIGNED=0; VERIFY_ONLY=0; POS=()
for a in "$@"; do case $a in --yes) YES=1;; --rearm) REARM=1;; --unsigned) UNSIGNED=1;; --verify-only) VERIFY_ONLY=1;;
  -*) echo "unknown option: $a" >&2; exit 2;; *) POS+=("$a");; esac; done
if [ $VERIFY_ONLY = 1 ]; then TRX=${POS[1]:-}; YES=0; REARM=0
else TARGET=${POS[1]:-}; TRX=${POS[2]:-}; fi
PORT=${PORT:-2022}; KEY=${KEY:-$HOME/.ssh/bluecave_rsa}
BASE=(-p $PORT -i $KEY -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10 -o BatchMode=yes -o LogLevel=ERROR)
LEGACY=(-o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa)
node() { ssh "${BASE[@]}" "${LEGACY[@]}" "$TARGET" "$@"; }
die() { echo "ABORT: $*" >&2; exit 1; }
LEB=126976

if [ $REARM = 0 ]; then
  [ -f "$TRX" ] || die "image not found: $TRX"
  echo "== signature"
  if [ $UNSIGNED = 1 ]; then echo "skipped (--unsigned): only for your own builds"
  else "${0:A:h}/verify-release.sh" "$TRX" || die "release verification failed (own unsigned build? use --unsigned)"; fi
  WORK=$(mktemp -d); trap 'rm -rf $WORK' EXIT
  echo "== image checks"
  CHECK=$(python3 - "$TRX" "$WORK/fullimage.img" <<'EOF'
import struct, sys, zlib, hashlib, math
LEB = 126976
d = open(sys.argv[1], 'rb').read()
magic, length, crc = struct.unpack('<4sII', d[:12]); offs = struct.unpack('<3I', d[16:28])
assert magic == b'HDR0', 'not a trx'
assert (zlib.crc32(d[12:length]) ^ 0xffffffff) & 0xffffffff == crc, 'trx CRC mismatch'
f = d[offs[0]:offs[1]]
assert f[:4] == b'\x27\x05\x19\x56' and f[32:64].split(b'\0')[0] == b'XRX500 Fullimage', 'not an XRX500 fullimage'
i = d.find(b'hsqs'); used = struct.unpack('<Q', d[i+40:i+48])[0]
k = d.find(b'\x27\x05\x19\x56', i + used - 16); ksz = struct.unpack('>I', d[k+12:k+16])[0] + 64
assert d[k+32:k+64].split(b'\0')[0].startswith(b'MIPS LTQCPE Linux'), 'kernel not found after rootfs'
open(sys.argv[2], 'wb').write(f)
print(f"rootfs_lebs={math.ceil(used/LEB)} kernel_lebs={math.ceil(ksz/LEB)} size={len(f)} sha256={hashlib.sha256(f).hexdigest()}")
EOF
) || die "image check failed"
  echo "$CHECK"
fi
if [ $VERIFY_ONLY = 1 ]; then echo "== verify-only OK (node not contacted; bank fit is checked on a real run)"; exit 0; fi
[ -n "$TARGET" ] || die "usage: $0 <user@node> <image.trx> [--yes] | <user@node> --rearm --yes | --verify-only <image.trx>"

echo "== node state"
STATE=$(node 'echo "fw=$(nvram get extendno) bank=$(sed -n "s/.*rootfsname=\([^ ]*\).*/\1/p" /proc/cmdline) update_chk=$(uboot_env --get --name update_chk) $(for v in /sys/class/ubi/ubi0_*; do printf "%s=%s " $(cat $v/name) $(cat $v/reserved_ebs); done) free_lebs=$(ubinfo /dev/ubi0 | sed -n "s/.*available logical eraseblocks: *\([0-9]*\).*/\1/p") tmp_kb=$(df /tmp | awk "NR==2{print \$4}")"') || die "can't reach $TARGET (official firmware expected)"
echo "$STATE"
if [[ $STATE == *bank=rootfsB* && $STATE == *update_chk=2\ * ]]; then NEW=A; ARM=3; KEEP=2
elif [[ $STATE == *bank=rootfsA* && $STATE == *update_chk=0\ * ]]; then NEW=B; ARM=1; KEEP=0
else die "running bank and update_chk don't match a committed state (B+2 or A+0); check by hand first"; fi
echo "running bank stays the fallback; trial image goes to bank $NEW (update_chk=$ARM)"

if [ $REARM = 0 ]; then
  RL=${${CHECK#*rootfs_lebs=}%% *}; KL=${${CHECK#*kernel_lebs=}%% *}; SZ=${${CHECK#*size=}%% *}; SHA=${CHECK#*sha256=}
  RA=${${STATE#*rootfs$NEW=}%% *}; KA=${${STATE#*kernel$NEW=}%% *}; FREE=${${STATE#*free_lebs=}%% *}; TMP=${${STATE#*tmp_kb=}%% *}
  [ $RL -le $(( RA + FREE )) ] || die "rootfs needs $RL LEBs, bank $NEW has $RA + $FREE free"
  [ $KL -le $(( KA + FREE )) ] || die "kernel needs $KL LEBs, bank $NEW has $KA + $FREE free"
  [ $(( SZ / 1024 + 20480 )) -le $TMP ] || die "not enough /tmp on the node ($TMP KB) for $SZ bytes"
  echo "fits bank $NEW: rootfs $RL/$RA (+$FREE free), kernel $KL/$KA"
fi

if [ $YES = 0 ]; then echo "== dry run OK. Re-run with --yes to write bank $NEW, arm the one-shot flag and reboot."; exit 0; fi

if [ $REARM = 0 ]; then
  echo "== upload"
  node 'cat > /tmp/fullimage.img' < $WORK/fullimage.img
  GOT=$(node "ls -l /tmp/fullimage.img | awk '{print \$5}'; openssl dgst -sha256 /tmp/fullimage.img | sed 's/.*= //'")
  [ "$GOT" = "$SZ"$'\n'"$SHA" ] || { node 'rm -f /tmp/fullimage.img'; die "upload mismatch: $GOT"; }
  echo "upload verified (size + sha256)"
  echo "== write bank $NEW"
  node 'echo 1 > /proc/sys/vm/drop_caches; /usr/sbin/upgrade /tmp/fullimage.img fullimage 0 1 2>&1 | grep -vE "Erasing|^$" | tail -4; rm -f /tmp/fullimage.img'
fi

echo "== arm one-shot trial (update_chk=$ARM)"
ARMED=$(node "uboot_env --set --name update_chk --value $ARM >/dev/null 2>&1; uboot_env --get --name update_chk")
if [ "$ARMED" != "$ARM" ]; then
  node "uboot_env --set --name update_chk --value $KEEP >/dev/null 2>&1; echo restored update_chk=\$(uboot_env --get --name update_chk)"
  die "could not arm the trial flag (got '$ARMED'); NOT rebooting"
fi
echo "update_chk=$ARM confirmed. Rebooting into the trial image on bank $NEW; any later reboot returns to the current bank."
node 'sync; (sleep 2; reboot) >/dev/null 2>&1 &'
