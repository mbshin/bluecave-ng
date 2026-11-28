#!/bin/sh
R=/w/newroot; Q="qemu-mips -L $R"
run() { echo "### $*"; $Q "$@" 2>&1 | grep -v "is not an ELF executable" | head -${N:-4}; echo "rc=$?"; }
cd /tmp
run $R/usr/sbin/openssl dgst -sha256 /w/smoke.sh
echo hello > p.txt
run $R/usr/sbin/openssl enc -aes-256-gcm -pbkdf2 -k pw -in p.txt -out c.bin
run $R/usr/sbin/openssl enc -aes-256-cbc -pbkdf2 -k pw -in p.txt -out c2.bin
run $R/usr/sbin/openssl enc -d -aes-256-cbc -pbkdf2 -k pw -in c2.bin
run $R/usr/sbin/openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out k.pem
run $R/usr/sbin/openssl req -new -x509 -key k.pem -subj /CN=t -days 1 -out c.pem
run $R/usr/sbin/openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out r.pem
OPENSSL_MODULES=$R/usr/lib/ossl-modules N=6 run $R/usr/sbin/openssl list -providers -provider legacy -provider default
OPENSSL_MODULES=$R/usr/lib/ossl-modules run $R/usr/sbin/openssl dgst -md4 -provider legacy -provider default p.txt
( $Q $R/usr/sbin/openssl s_server -accept 14433 -cert c.pem -key k.pem -www >/dev/null 2>&1 & ); sleep 4
echo Q | N=40 run $R/usr/sbin/openssl s_client -connect 127.0.0.1:14433 -brief 2>&1 | grep -E "Protocol|Cipher|CONNECTION|error|rc="
pkill -f s_server
N=2 run $R/bin/hostapd -v
N=2 run $R/bin/wpa_supplicant -v
N=2 run $R/usr/sbin/openvpn --version
ls $R/usr/sbin/ | grep -i dropbear
N=3 run $R/usr/sbin/dropbearkey -t ed25519 -f /tmp/hk
N=3 run $R/usr/sbin/dropbearkey -t ecdsa -f /tmp/hk2
