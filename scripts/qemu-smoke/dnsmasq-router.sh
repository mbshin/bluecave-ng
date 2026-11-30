#!/bin/sh
# dnsmasq from the image under qemu-mips with a router-mode style config
# (the options rc/services.c start_dnsmasq() writes). Run in alpine:
#   docker run --rm --user 0 --cap-add NET_ADMIN -v $PWD:/w:Z alpine:3.20 sh -c \
#     'apk add -q qemu-mips bind-tools && sh /w/dnsmasq-router.sh'
# Covers: config parsing (--test), version/compile options, DNS answers from
# address=/hosts, upstream forwarding, cache. DHCP needs raw sockets on a real
# interface and is not covered here.
set -eu
R=${ROOT:-/w/newroot}
Q="qemu-mips -L $R $R/usr/sbin/dnsmasq"
T=$(mktemp -d)
cat > $T/hosts <<'EOF'
192.0.2.10 printer.lan printer
EOF
cat > $T/dnsmasq.conf <<EOF
pid-file=$T/dnsmasq.pid
user=root
port=5353
listen-address=127.0.0.1
bind-interfaces
no-resolv
server=1.1.1.1
server=9.9.9.9
domain=lan
expand-hosts
addn-hosts=$T/hosts
address=/router.asus.com/192.0.2.1
interface-name=router.lan,lo
cache-size=1500
dns-forward-max=150
dhcp-range=lan,192.0.2.100,192.0.2.200,255.255.255.0,86400s
dhcp-option=lan,3,192.0.2.1
dhcp-option=lan,6,192.0.2.1
dhcp-option-force=lan,252,"\n"
dhcp-host=02:00:00:00:00:01,192.0.2.50
dhcp-authoritative
dhcp-lease-max=253
dhcp-leasefile=$T/leases
no-dhcp-interface=eth9
EOF
echo "== version"; $Q --version | head -3
echo "== --test"; $Q --test -C $T/dnsmasq.conf
$Q -k -C $T/dnsmasq.conf --log-queries --log-facility=$T/log & P=$!
sleep 3
kill -0 $P 2>/dev/null || { echo "dnsmasq didn't start"; exit 1; }
fail=0
q() { r=$(dig +short +time=3 +tries=2 -p 5353 @127.0.0.1 "$1" A | grep -E '^[0-9.]+$' | head -1); echo "$1 -> ${r:-<none>}"; [ -n "$2" ] && [ "$r" != "$2" ] && fail=1; [ -z "$2" ] && [ -z "$r" ] && fail=1; true; }
echo "== queries"
q router.asus.com 192.0.2.1
q printer.lan 192.0.2.10
q printer 192.0.2.10
q example.com ""
q example.com ""   # second time from cache
kill $P; wait $P 2>/dev/null || true
grep -c 'cached example.com' $T/log | sed 's/^/cache hits: /'
grep -qE 'cached example.com' $T/log || fail=1
grep -iE 'crash|segfault|failed' $T/log | head -5 || true
[ $fail = 0 ] && echo "dnsmasq-router: PASS" || { echo "dnsmasq-router: FAIL"; exit 1; }
