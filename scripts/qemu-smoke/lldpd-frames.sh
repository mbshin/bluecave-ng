#!/bin/sh
# lldpd + lldpcli from the image under qemu-mips. Runs the daemon on one end of
# a veth pair, sends LLDP/CDP/SONMP frames (well-formed and malformed: the
# shapes fixed by the upstream backports for CVE-2020-27827, CVE-2021-43612,
# CVE-2023-41910) from the other end, then checks that:
#   1. lldpd is still alive
#   2. lldpcli (liblldpctl) can talk to it and lists the well-formed LLDP neighbor
#   3. lldpd accepts ASUS's -s <hostname> option (AiMesh starts it that way)
# Run in alpine as root with NET_ADMIN (veth + raw sockets):
#   docker run --rm --user 0 --cap-add NET_ADMIN --cap-add NET_RAW -e ROOT=/w/imgroot \
#     -v $PWD:/w:Z alpine:3.20 sh -c 'apk add -q qemu-mips python3 iproute2 && sh /w/lldpd-frames.sh'
set -eu
R=${ROOT:-/w/newroot}
Q="qemu-mips -L $R -E LD_LIBRARY_PATH=/lib:/usr/lib"
fail=0
# python3 pulls in the host's x86 /usr/lib/libgcc_s.so.1, which shadows the image's
# /lib copy for lldpcli under qemu -L: hide it while the MIPS binaries run
hide_host_libgcc() { [ -e /usr/lib/libgcc_s.so.1 ] && mv /usr/lib/libgcc_s.so.1 /usr/lib/libgcc_s.so.1.host || true; }
show_host_libgcc() { [ -e /usr/lib/libgcc_s.so.1.host ] && mv /usr/lib/libgcc_s.so.1.host /usr/lib/libgcc_s.so.1 || true; }
hide_host_libgcc
echo "== version"; $Q $R/usr/sbin/lldpd -v 2>&1 | head -1; $Q $R/usr/sbin/lldpcli -v 2>&1 | head -1
ip link add vl0 type veth peer name vl1; ip link set vl0 up; ip link set vl1 up
# privsep user/dir as configured (nobody/root, /var/run/lldpd)
grep -q '^nobody:' /etc/passwd || echo 'nobody:x:65534:65534::/:/sbin/nologin' >> /etc/passwd
mkdir -p /var/run/lldpd
$Q $R/usr/sbin/lldpd -dd -c -e -s BLUECAVE -I vl0 -u /var/run/lldpd.socket -L /bin/true > d.log 2>&1 & D=$!
sleep 4
# lldpd stays paused until lldpcli configures it (it can't exec the MIPS lldpcli itself here)
$Q $R/usr/sbin/lldpcli -u /var/run/lldpd.socket resume >/dev/null 2>&1 || true
sleep 1
kill -0 $D 2>/dev/null || { echo "lldpd did not start"; cat d.log | tail -20; exit 1; }
show_host_libgcc
python3 - <<'EOF'
import socket, struct, time
s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW); s.bind(('vl1', 0))
src = bytes.fromhex('020000000001')
def tlv(t, v): return struct.pack('>H', (t << 9) | len(v)) + v
def lldp(extra=b''):
    body = tlv(1, b'\x04' + src) + tlv(2, b'\x05' + b'port1') + tlv(3, b'\x00\x78') + tlv(5, b'qemu-peer') + extra + tlv(0, b'')
    return bytes.fromhex('0180c200000e') + src + b'\x88\xcc' + body
def llc_snap(dst, oui_pid, payload):
    p = b'\xaa\xaa\x03' + oui_pid + payload
    return dst + src + struct.pack('>H', len(p)) + p
cdp_dst = bytes.fromhex('01000ccccccc')
def cdp(tlvs):
    return llc_snap(cdp_dst, b'\x00\x00\x0c\x20\x00', b'\x02\xb4\x00\x00' + tlvs)
def ctlv(t, v): return struct.pack('>HH', t, 4 + len(v)) + v
frames = []
# well-formed LLDP (the neighbor lldpcli must see)
frames.append(lldp())
# LLDP with repeated/unknown TLVs (memory-leak paths, CVE-2020-27827)
frames += [lldp(tlv(127, b'\x00\x12\x0f\x01' + b'\x00' * 5) * 3 + tlv(8, b'\x05\x01\x0a\x00\x00\x01\x02\x00\x00\x00\x00\x00') * 4 + tlv(4, b'x') * 3)] * 20
# truncated LLDP TLV
frames.append(bytes.fromhex('0180c200000e') + src + b'\x88\xcc' + tlv(1, b'\x04' + src)[:-3])
# CDP with an address TLV claiming more addresses than present (CVE-2023-41910)
frames.append(cdp(ctlv(1, b'cdp-peer') + ctlv(2, struct.pack('>I', 50) + b'\x01\x01\xcc\x00\x04\x0a\x00') + ctlv(3, b'Gi0/1')))
# SONMP frame cut short (CVE-2021-43612 reads past it)
frames.append(llc_snap(bytes.fromhex('0100810000 00'.replace(' ', '')), b'\x00\x00\x81\x01\xa2', b'\x0a\x00\x00\x02'))
# the well-formed neighbor again, last, from its own MAC
src = bytes.fromhex('020000000002'); frames.append(lldp())
for f in frames:
    s.send(f.ljust(60, b'\x00')); time.sleep(0.05)
print(f"sent {len(frames)} frames")
EOF
hide_host_libgcc
sleep 4
if kill -0 $D 2>/dev/null; then echo "alive: OK"; else echo "alive: FAIL (lldpd exited)"; tail -20 d.log; fail=1; fi
N=$($Q $R/usr/sbin/lldpcli -u /var/run/lldpd.socket show neighbors 2>&1 || true)
if echo "$N" | grep -q 'qemu-peer'; then echo "lldpcli neighbors: OK"; else echo "lldpcli neighbors: FAIL"; echo "$N" | head -20; tail -15 d.log; fail=1; fi
C=$($Q $R/usr/sbin/lldpcli -u /var/run/lldpd.socket show chassis 2>&1 || true)
if echo "$C" | grep -q 'BLUECAVE'; then echo "-s hostname: OK"; else echo "-s hostname: not shown"; echo "$C" | head -12; fi
kill $D 2>/dev/null || true
[ $fail = 0 ] && echo "lldpd-frames: PASS" || { echo "lldpd-frames: FAIL"; exit 1; }
