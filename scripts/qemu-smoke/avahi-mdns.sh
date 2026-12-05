#!/bin/sh
# avahi-daemon from the image under qemu-mips, configured like an AiMesh node
# (ASUS CNAME aliases, wide-area on). Checks that the patched daemon:
#   1. accepts the node's config keys and finishes startup
#   2. establishes the ASUS aliases (findasus, BLUE_CAVE) through the CNAME code
#   3. stays alive while mDNS traffic (including malformed packets) arrives
# Limitation: qemu-user doesn't translate IP_PKTINFO control messages for MIPS,
# so avahi drops every received packet as "from invalid interface" before
# parsing it, and its own multicast sends fail. The packet parser is therefore
# NOT exercised here; check mDNS answers on the device (e.g. resolving the
# node's .local name) during the trial.
# Run in alpine as root:
#   docker run --rm --user 0 --cap-add NET_ADMIN --cap-add NET_RAW --cap-add SYS_ADMIN \
#     -e ROOT=/w/imgroot -v $PWD:/w:Z alpine:3.20 \
#     sh -c 'apk add -q qemu-mips python3 iproute2 && sh /w/avahi-mdns.sh'
set -eu
R=${ROOT:-/w/newroot}
Q="qemu-mips -L $R -E LD_LIBRARY_PATH=/lib:/usr/lib"
fail=0
# peer end in its own netns, held by a sleeping process and entered through
# /proc (no mounts: `ip netns add` needs one, which Docker's AppArmor profile
# on GitHub runners blocks; `ip -n`/`ip netns exec` remount /sys, which
# rootless Docker refuses)
unshare -n sleep 600 & P=$!
sleep 1
N="nsenter --net=/proc/$P/ns/net"
trap 'kill $P 2>/dev/null' EXIT
ip link add va0 type veth peer name va1
ip link set va1 netns $P
ip addr add 10.77.0.1/24 dev va0; ip link set va0 up multicast on
$N ip addr add 10.77.0.2/24 dev va1; $N ip link set va1 up multicast on; $N ip link set lo up
$N ip route add 224.0.0.0/4 dev va1
T=$(mktemp -d)
cat > $T/avahi-daemon.conf <<'CONF'
[server]
user=root
host-name=BLUE_CAVE-TEST
aliases=findasus,BLUE_CAVE
aliases_llmnr=findasus,BLUE_CAVE
use-ipv4=yes
use-ipv6=no
allow-interfaces=va0
ratelimit-interval-usec=1000000
ratelimit-burst=1000
[wide-area]
enable-wide-area=yes
[publish]
publish-a-on-ipv6=no
publish-aaaa-on-ipv4=no
CONF
mkdir -p /var/run/avahi-daemon
$Q $R/usr/sbin/avahi-daemon -f $T/avahi-daemon.conf --no-drop-root --no-rlimits --no-proc-title > $T/d.log 2>&1 & D=$!
i=0; while [ $i -lt 30 ] && ! grep -q 'Alias name "findasus" successfully established' $T/d.log; do sleep 1; i=$((i+1)); done
echo "== version: $(head -1 $T/d.log)"
if grep -q 'Server startup complete' $T/d.log; then echo "startup: OK"; else echo "startup: FAIL"; fail=1; fi
for a in findasus BLUE_CAVE; do
  if grep -q "Alias name \"$a\" successfully established" $T/d.log; then echo "alias $a: OK"; else echo "alias $a: FAIL"; fail=1; fi
done
$N python3 - <<'EOF'
import socket, struct, time
def name(n): return b''.join(bytes([len(l)]) + l.encode() for l in n.split('.')) + b'\0'
def hdr(qd=0, an=0, flags=0x8400): return struct.pack('>HHHHHH', 0, flags, qd, an, 0, 0)
def rr(n, t, rdata, rdlen=None):
    return n + struct.pack('>HHIH', t, 0x8001, 120, len(rdata) if rdlen is None else rdlen) + rdata
pkts = [
    hdr(an=1) + rr(name('x.local'), 1, b'\x0a\x00\x00\x01', rdlen=60000),
    hdr(an=1) + rr(name('t._http._tcp.local'), 16, b'\xff' + b'a' * 255 + b'\x05x'),
    hdr(an=1) + rr(name('z.local'), 16, b''),
    hdr(an=1) + b'\x01a\xc0\x0c' + struct.pack('>HHIH', 1, 1, 120, 4) + b'\x0a\0\0\1',
    hdr(qd=1, flags=0) + name('BLUE_CAVE-TEST.local') + b'\0\x01\0\x01',
]
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton('10.77.0.2'))
s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
s.bind(('10.77.0.2', 5353))
for _ in range(10):
    for p in pkts:
        s.sendto(p, ('224.0.0.251', 5353)); s.sendto(p, ('10.77.0.1', 5353)); time.sleep(0.01)
print(f"sent {20 * len(pkts)} packets")
EOF
sleep 3
if kill -0 $D 2>/dev/null; then echo "alive: OK"; else echo "alive: FAIL (avahi-daemon exited)"; fail=1; fi
grep -iE 'assert|abort|segfault' $T/d.log && fail=1 || true
kill $D 2>/dev/null || true
[ $fail = 0 ] && echo "avahi-mdns: PASS" || { echo "avahi-mdns: FAIL"; tail -15 $T/d.log; exit 1; }
