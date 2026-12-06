#!/bin/sh
# openvpn from the image under qemu-mips with configs shaped like the ones
# ASUS's prebuilt libvpn writes (cipher X, comp-lzo, tls-auth, secret static.key).
# Checks the Blue Cave NG 2.4-compat defaults:
#   1. TLS server (libvpn style: cipher AES-128-CBC, comp-lzo adaptive, tls-auth)
#      with a client that only offers AES-128-CBC (2.4 peer with ncp off):
#      the session must come up and use AES-128-CBC
#   2. same server with a modern client: negotiates AES-256-GCM
#   3. static-key mode (secret static.key) with BF-CBC: needs the
#      static-crypto allowance and the OpenSSL legacy provider
# Uses --dev null (no tun device needed). Run in alpine:
#   docker run --rm --user 0 -v $PWD:/w:Z alpine:3.20 sh -c \
#     'apk add -q qemu-mips openssl && sh /w/openvpn-compat.sh'
set -eu
R=${ROOT:-/w/newroot}
# /usr/lib first: qemu -L falls back to the host for paths missing in $R, and
# alpine's openssl package now installs an x86 /lib/libz.so.1 (the image has it in /usr/lib)
O="qemu-mips -L $R -E LD_LIBRARY_PATH=/usr/lib:/lib $R/usr/sbin/openvpn"
T=$(mktemp -d); cd $T
echo "== version"; $O --version 2>&1 | head -1
# PKI (host openssl)
openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.crt -days 2 -subj /CN=ca 2>/dev/null
for n in server client; do
  openssl req -newkey rsa:2048 -nodes -keyout $n.key -out $n.csr -subj /CN=$n 2>/dev/null
  # keyUsage too: --remote-cert-tls checks both (like easy-rsa certs)
  printf 'keyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=%s\n' "$( [ $n = server ] && echo serverAuth || echo clientAuth )" > $n.ext
  openssl x509 -req -in $n.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out $n.crt -days 2 -extfile $n.ext 2>/dev/null
done
$O --genkey secret ta.key >/dev/null 2>&1 || $O --genkey --secret ta.key
cp ta.key static.key
fail=0
run_pair() { # name, server opts, client opts, expect regex in client log
  name=$1; sopt=$2; copt=$3; want=$4
  $O --dev null --proto udp --port 11940 --verb 4 $sopt > s.log 2>&1 & S=$!
  sleep 2
  $O --dev null --proto udp --remote 127.0.0.1 11940 --nobind --verb 4 $copt > c.log 2>&1 & C=$!
  i=0; while [ $i -lt 40 ] && ! grep -q 'Initialization Sequence Completed' c.log; do sleep 1; i=$((i+1)); done
  kill $S $C 2>/dev/null; wait $S $C 2>/dev/null || true
  if grep -q 'Initialization Sequence Completed' c.log && grep -qE "$want" c.log; then
    echo "$name: OK ($(grep -oE "$want" c.log | head -1))"
  else
    echo "$name: FAIL"; grep -iE "error|fatal|alert|verify|provider" c.log | head -12; fail=1
  fi
}
TLS_S="--tls-server --ca ca.crt --cert server.crt --key server.key --dh none --tls-auth ta.key 0 --cipher AES-128-CBC --comp-lzo adaptive --keepalive 10 30"
TLS_C="--tls-client --ca ca.crt --cert client.crt --key client.key --tls-auth ta.key 1 --remote-cert-tls server --comp-lzo adaptive"
echo "== tls, 2.4-style peer (AES-128-CBC only)"
run_pair "old-peer" "$TLS_S" "$TLS_C --data-ciphers AES-128-CBC --cipher AES-128-CBC" "Data Channel: cipher 'AES-128-CBC'"
echo "== tls, modern peer"
run_pair "modern-peer" "$TLS_S" "$TLS_C" "Data Channel: cipher 'AES-256-GCM'"
echo "== static key, BF-CBC"
run_pair "static-bf" "--secret static.key --cipher BF-CBC --ifconfig 10.8.0.1 10.8.0.2" "--secret static.key --cipher BF-CBC --ifconfig 10.8.0.2 10.8.0.1" "Static Encrypt: Cipher 'BF-CBC'|BF-CBC"
[ $fail = 0 ] && echo "openvpn-compat: PASS" || { echo "openvpn-compat: FAIL"; exit 1; }
