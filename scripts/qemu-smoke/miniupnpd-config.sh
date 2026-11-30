#!/bin/sh
# miniupnpd from the image under qemu-mips: it loads (libuuid, libssp, libip4tc),
# reports its version, and accepts the config that rc's start_upnp() writes
# (all 16 options). Firewall setup needs a real netfilter and isn't covered.
#   docker run --rm --user 0 -v $PWD:/w:Z alpine:3.20 sh -c \
#     'apk add -q qemu-mips && sh /w/miniupnpd-config.sh'
set -eu
R=${ROOT:-/w/newroot}
M="qemu-mips -L $R $R/usr/sbin/miniupnpd"
T=$(mktemp -d)
echo "== version"; $M --version 2>&1 | head -2
cat > $T/good.conf <<'EOF'
ext_ifname=lo
listening_ip=lo
port=0
enable_upnp=yes
enable_natpmp=yes
secure_mode=yes
upnp_forward_chain=FUPNP
upnp_nat_chain=VUPNP
notify_interval=60
system_uptime=yes
friendly_name=Test Router
model_name=Test
model_description=Test
model_number=1
serial=00000000
uuid=3d3cec3a-8cf0-11e0-98ee-001a6bd2d07e
lease_file=/tmp/upnp.leases
clean_ruleset_threshold=10
clean_ruleset_interval=600
allow 1024-65535 192.0.2.0/24 1024-65535
deny 0-65535 0.0.0.0/0 0-65535
EOF
sed 's/^notify_interval=60$/no_such_option=1/' $T/good.conf > $T/bad.conf
fail=0
# -d: foreground + debug. The daemon will stop at firewall init in a container;
# what matters is that config parsing passes for good.conf and fails for bad.conf.
g=$(timeout 10 $M -f $T/good.conf -d 2>&1 || true)
b=$(timeout 10 $M -f $T/bad.conf -d 2>&1 || true)
echo "== good.conf"; echo "$g" | grep -iE 'error|unknown|invalid|parse|option' | head -5 || true
echo "== bad.conf";  echo "$b" | grep -iE 'error|unknown|invalid|parse|option' | head -3 || true
echo "$g" | grep -qiE 'parsing error|unrecognized|unknown option|error reading config' && { echo "good.conf rejected"; fail=1; }
echo "$b" | grep -qiE 'parsing error|unrecognized|unknown option|error reading config|no_such_option' || { echo "bad.conf not rejected (parser not exercised?)"; fail=1; }
[ $fail = 0 ] && echo "miniupnpd-config: PASS" || { echo "miniupnpd-config: FAIL"; exit 1; }
