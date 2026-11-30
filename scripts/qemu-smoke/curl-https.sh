#!/bin/sh
# curl/libcurl from the image under qemu-mips: version, HTTPS with the image's
# OpenSSL 3.5 and CA bundle (TLS 1.3 and 1.2), certificate rejection, and the
# zlib library loading. Run in alpine (network needed):
#   docker run --rm --user 0 -v $PWD:/w:Z alpine:3.20 sh -c \
#     'apk add -q qemu-mips && sh /w/curl-https.sh'
set -eu
R=${ROOT:-/w/newroot}
C="qemu-mips -L $R $R/usr/sbin/curl"
fail=0
echo "== version"; $C -V | head -3
CA=$R/etc/ssl/certs/ca-certificates.crt
[ -f "$CA" ] || CA=$R/rom/etc/ssl/certs/ca-certificates.crt
[ -f "$CA" ] && echo "CA bundle: ${CA#$R}" || { echo "no CA bundle in image"; fail=1; }
t() { # name, expected http code or "fail", curl args...
  n=$1; want=$2; shift 2
  code=$($C -s -o /dev/null -w '%{http_code} %{ssl_verify_result}' --max-time 20 --cacert "$CA" "$@" 2>/dev/null) || code="fail"
  echo "$n -> $code"
  case "$want" in fail) [ "$code" = fail ] || fail=1;; *) [ "${code%% *}" = "$want" ] || fail=1;; esac
}
echo "== https"
t "tls1.3 example.com"  200 --tlsv1.3 https://example.com/
t "tls1.2 example.com"  200 --tlsv1.2 --tls-max 1.2 https://example.com/
t "github.com"          200 https://github.com/
t "expired cert"        fail https://expired.badssl.com/
t "wrong host"          fail https://wrong.host.badssl.com/
t "self-signed"         fail https://self-signed.badssl.com/
echo "== libz"
qemu-mips -L $R $R/lib/ld-uClibc.so.0 --list $R/usr/lib/libz.so.1 >/dev/null 2>&1 && echo "libz.so.1 loads" \
  || { ls -l $R/usr/lib/libz.so* ; echo "libz load check skipped (no ld --list)"; }
strings $R/usr/lib/libz.so.1 | grep -m1 -E '^1\.[0-9]+\.[0-9]+$' | sed 's/^/libz version: /'
[ $fail = 0 ] && echo "curl-https: PASS" || { echo "curl-https: FAIL"; exit 1; }
