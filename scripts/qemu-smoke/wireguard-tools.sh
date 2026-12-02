#!/bin/sh
# WireGuard userspace from the image under qemu-mips: `wg` runs, generates
# and derives keys, and the module file is present without a vermagic string
# that the vendor kernel (which strips vermagic from all modules) would reject.
# The kernel side (insmod, `ip link add wg0 type wireguard`, handshakes) can
# only be checked on the device.
# Run in alpine:
#   docker run --rm --user 0 -e ROOT=/w/imgroot -v $PWD:/w:Z alpine:3.20 \
#     sh -c 'apk add -q qemu-mips && sh /w/wireguard-tools.sh'
set -eu
R=${ROOT:-/w/newroot}
Q="qemu-mips -L $R -E LD_LIBRARY_PATH=/lib:/usr/lib"
fail=0
ok() { echo "$1: OK${2:+ ($2)}"; }
bad() { echo "$1: FAIL${2:+ ($2)}"; fail=1; }

v=$($Q $R/usr/sbin/wg --version 2>&1 | head -1)
case "$v" in wireguard-tools*) ok version "$v";; *) bad version "$v";; esac

priv=$($Q $R/usr/sbin/wg genkey 2>&1)
[ ${#priv} = 44 ] && ok genkey || bad genkey "$priv"
pub=$(echo "$priv" | $Q $R/usr/sbin/wg pubkey 2>&1)
[ ${#pub} = 44 ] && [ "$pub" != "$priv" ] && ok pubkey || bad pubkey "$pub"
pub2=$(echo "$priv" | $Q $R/usr/sbin/wg pubkey 2>&1)
[ "$pub" = "$pub2" ] && ok "pubkey deterministic" || bad "pubkey deterministic"
psk=$($Q $R/usr/sbin/wg genpsk 2>&1)
[ ${#psk} = 44 ] && ok genpsk || bad genpsk

M=$R/lib/modules/3.10.104/kernel/drivers/net/wireguard.ko
if [ -f "$M" ]; then
  ok module "$(wc -c < $M) bytes"
  if grep -aq 'vermagic=' "$M"; then bad "module vermagic" "present: $(grep -ao 'vermagic=[^[:cntrl:]]*' $M | head -1)"
  else ok "module vermagic" "none, like the image's other modules"; fi
  grep -aq 'license=GPL' "$M" && ok "module license" || bad "module license"
else
  bad module "missing $M"
fi
grep -aq '/jffs/configs/wireguard/wg0.conf' $R/sbin/rc && ok "rc wireguard service" || bad "rc wireguard service"
[ $fail = 0 ] && echo "wireguard-tools: PASS" || { echo "wireguard-tools: FAIL"; exit 1; }
