#!/bin/sh
# stubby (getdns 1.7.3 / stubby 0.4.3) from the build under qemu-mips:
# config check, then a real DNS-over-TLS query to 1.1.1.1:853 through stubby
# with strict authentication, plus a wrong-hostname negative test.
# Run in alpine (network needed):
#   docker run --rm --user 0 -e ROOT=/w/imgroot -v $PWD:/w:Z alpine:3.20 sh -c \
#     'apk add -q qemu-mips bind-tools && sh /w/scripts/qemu-smoke/stubby-dot.sh'
# ROOT = extracted image rootfs (for uClibc, libssl.so.3, CA bundle);
# BIN  = dir holding stubby (default: the image's /usr/sbin); getdns_query is optional.
# Skips (PASS) if the image has no stubby, i.e. a build without DNSPRIVACY.
set -u
R=${ROOT:-/w/imgroot}
B=${BIN:-$R/usr/sbin}
[ -x $B/stubby ] || { echo "no stubby in image: skipped"; echo "stubby-dot: PASS (skipped)"; exit 0; }
Q="qemu-mips -L $R"
fail=0
CA=/rom/etc/ssl/certs/ca-certificates.crt
mk() { # name, listen port, tls_auth_name, profile(1=strict)
cat > /tmp/$1.yml <<EOF
resolution_type: GETDNS_RESOLUTION_STUB
dns_transport_list:
  - GETDNS_TRANSPORT_TLS
$( [ "$4" = 1 ] || printf '  - GETDNS_TRANSPORT_UDP\n  - GETDNS_TRANSPORT_TCP\n' )
tls_authentication: $( [ "$4" = 1 ] && echo GETDNS_AUTHENTICATION_REQUIRED || echo GETDNS_AUTHENTICATION_NONE )
tls_query_padding_blocksize: 128
tls_ca_file: "$CA"
appdata_dir: "/tmp"
edns_client_subnet_private: 1
round_robin_upstreams: 1
idle_timeout: 9000
tls_connection_retries: 2
tls_backoff_time: 900
timeout: 3000
listen_addresses:
  - 127.0.0.1@$2
upstream_recursive_servers:
  - address_data: 1.1.1.1
    tls_auth_name: "$3"
EOF
}
echo "== version"
$Q $B/stubby -V
mk good 5353 cloudflare-dns.com 1
mk bad 5354 wrong.example.com 1
echo "== config check (stubby -i)"
$Q $B/stubby -i -C /tmp/good.yml > /tmp/i.out 2>&1; rc=$?
grep -E '"tls_authentication"|"tls_auth_name"|"listen_addresses"|"address_data"|"tls_ca_file"' /tmp/i.out | head -8
grep -q 'GETDNS_AUTHENTICATION_REQUIRED' /tmp/i.out && echo "stubby -i: rc=$rc, config parsed" || { echo "stubby -i failed (rc=$rc)"; cat /tmp/i.out | tail -5; fail=1; }

echo "== DoT via stubby (strict, cloudflare-dns.com)"
$Q $B/stubby -C /tmp/good.yml -l > /tmp/good.log 2>&1 &
G=$!
$Q $B/stubby -C /tmp/bad.yml -l > /tmp/bad.log 2>&1 &
X=$!
sleep 4
for n in example.com www.wikipedia.org; do
  a=$(dig +time=10 +tries=1 +short @127.0.0.1 -p 5353 $n A | tail -1)
  echo "$n -> ${a:-<none>}"; [ -n "$a" ] || fail=1
done
st=$(dig +time=10 +tries=1 @127.0.0.1 -p 5353 example.com AAAA | grep -o 'status: [A-Z]*')
echo "example.com AAAA -> $st"; [ "$st" = "status: NOERROR" ] || fail=1
echo "== strict with wrong tls_auth_name must fail"
st=$(dig +time=10 +tries=1 @127.0.0.1 -p 5354 example.com A | grep -o 'status: [A-Z]*')
echo "wrong hostname -> ${st:-timeout}"; [ "$st" = "status: NOERROR" ] && fail=1
kill $G $X 2>/dev/null
echo "== stubby log (good)"; grep -iE 'tls|auth|verif|error|STARTTLS|Conn' /tmp/good.log | head -6
echo "== stubby log (bad)";  grep -iE 'verify|auth|fail|error' /tmp/bad.log | head -4

if [ -x $B/getdns_query ]; then
  echo "== getdns_query direct DoT, strict"
  # getdns_query is built without YAML: give it a JSON config
  echo "{ \"tls_ca_file\": \"$CA\" }" > /tmp/q.conf
  $Q $B/getdns_query -C /tmp/q.conf -s -l L -m @1.1.1.1~cloudflare-dns.com example.com A 2>&1 \
    | grep -E '"status"' || fail=1
  $Q $B/getdns_query -C /tmp/q.conf -s -l L -m @1.1.1.1~wrong.example.com example.com A 2>&1 \
    | grep -q 'GETDNS_RESPSTATUS_GOOD' && fail=1
fi
[ $fail = 0 ] && echo "stubby-dot: PASS" || { echo "stubby-dot: FAIL"; exit 1; }
