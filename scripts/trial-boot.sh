#!/bin/zsh
# One-shot trial boot of a custom image on the Blue Cave (see docs/FLASHING.md,
# "Manual trial boot"). Dry run unless --yes is given.
#
#   scripts/trial-boot.sh <user@node> <image.trx>          # checks only
#   scripts/trial-boot.sh <user@node> <image.trx> --yes    # write bank A, arm, reboot
#   scripts/trial-boot.sh <user@node> --rearm --yes        # bank A already holds it: arm + reboot
#
# Safety:
# - requires the node to run from bank B (official), so bank B stays the fallback
# - checks .trx CRC, fullimage layout and that rootfs/kernel fit bank A
# - verifies size + SHA-256 of the upload on the node
# - after `upgrade` (which sets update_chk=0 = permanent A) immediately sets
#   update_chk=3 (boot A once, then B) and reads it back; if that fails it
#   restores update_chk=2 and does NOT reboot
# Any reboot or power cycle after the trial boot returns to bank B.
set -eu
TARGET=$1; shift
TRX=""; YES=0; REARM=0
for a in "$@"; do case $a in --yes) YES=1;; --rearm) REARM=1;; *) TRX=$a;; esac; done
PORT=${PORT:-2022}; KEY=${KEY:-$HOME/.ssh/bluecave_rsa}
BASE=(-p $PORT -i $KEY -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10 -o BatchMode=yes -o LogLevel=ERROR)
LEGACY=(-o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa)
node() { ssh "${BASE[@]}" "${LEGACY[@]}" "$TARGET" "$@"; }
die() { echo "ABORT: $*" >&2; exit 1; }
LEB=126976

echo "== node state"
STATE=$(node 'echo "fw=$(nvram get extendno) bank=$(sed -n "s/.*rootfsname=\([^ ]*\).*/\1/p" /proc/cmdline) update_chk=$(uboot_env --get --name update_chk) rootfsA=$(cat /sys/class/ubi/ubi0_1/reserved_ebs) kernelA=$(cat /sys/class/ubi/ubi0_0/reserved_ebs) free_lebs=$(ubinfo /dev/ubi0 | sed -n "s/.*available logical eraseblocks: *\([0-9]*\).*/\1/p") tmp_kb=$(df /tmp | awk "NR==2{print \$4}")"') || die "can't reach $TARGET (official firmware expected)"
echo "$STATE"
[[ $STATE == *bank=rootfsB* ]] || die "node is not running from bank B; refusing (bank B must be the fallback)"
[[ $STATE == *update_chk=2* ]] || die "update_chk is not 2; check the bank state by hand first"

if [ $REARM = 0 ]; then
  [ -f "$TRX" ] || die "image not found: $TRX"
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
  RL=${${CHECK#*rootfs_lebs=}%% *}; KL=${${CHECK#*kernel_lebs=}%% *}; SZ=${${CHECK#*size=}%% *}; SHA=${CHECK#*sha256=}
  RA=${${STATE#*rootfsA=}%% *}; KA=${${STATE#*kernelA=}%% *}; FREE=${${STATE#*free_lebs=}%% *}; TMP=${${STATE#*tmp_kb=}%% *}
  [ $RL -le $(( RA + FREE )) ] || die "rootfs needs $RL LEBs, bank A has $RA + $FREE free"
  [ $KL -le $(( KA + FREE )) ] || die "kernel needs $KL LEBs, bank A has $KA + $FREE free"
  [ $(( SZ / 1024 + 20480 )) -le $TMP ] || die "not enough /tmp on the node ($TMP KB) for $SZ bytes"
  echo "fits bank A: rootfs $RL/$RA (+$FREE free), kernel $KL/$KA"
fi

if [ $YES = 0 ]; then echo "== dry run OK. Re-run with --yes to write bank A, arm the one-shot flag and reboot."; exit 0; fi

if [ $REARM = 0 ]; then
  echo "== upload"
  node 'cat > /tmp/fullimage.img' < $WORK/fullimage.img
  GOT=$(node "ls -l /tmp/fullimage.img | awk '{print \$5}'; openssl dgst -sha256 /tmp/fullimage.img | sed 's/.*= //'")
  [ "$GOT" = "$SZ"$'\n'"$SHA" ] || { node 'rm -f /tmp/fullimage.img'; die "upload mismatch: $GOT"; }
  echo "upload verified (size + sha256)"
  echo "== write bank A"
  node 'echo 1 > /proc/sys/vm/drop_caches; /usr/sbin/upgrade /tmp/fullimage.img fullimage 0 1 2>&1 | grep -vE "Erasing|^$" | tail -4; rm -f /tmp/fullimage.img'
fi

echo "== arm one-shot trial (update_chk=3)"
ARMED=$(node 'uboot_env --set --name update_chk --value 3 >/dev/null 2>&1; uboot_env --get --name update_chk')
if [ "$ARMED" != "3" ]; then
  node 'uboot_env --set --name update_chk --value 2 >/dev/null 2>&1; echo "restored update_chk=$(uboot_env --get --name update_chk)"'
  die "could not arm the trial flag (got '$ARMED'); NOT rebooting"
fi
echo "update_chk=3 confirmed. Rebooting into the trial image; any later reboot returns to bank B."
node 'sync; (sleep 2; reboot) >/dev/null 2>&1 &'
