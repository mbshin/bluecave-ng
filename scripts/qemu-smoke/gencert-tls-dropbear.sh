#!/bin/sh
R=/w/newroot; O="qemu-mips -L $R $R/usr/sbin/openssl"
f() { grep -v "is not an ELF executable"; }
mkdir -p /tmp/etc && cd /tmp/etc && cp $R/rom/etc/openssl.cnf . && cp -L openssl.cnf openssl.config
echo "0.commonName=CN" >> openssl.config; echo "0.commonName_value=192.168.50.1" >> openssl.config
OPENSSL_CONF=/tmp/etc/openssl.config $O req -new -out /tmp/cert.csr -keyout /tmp/privkey.pem -newkey rsa:2048 -passout pass:password 2>&1 | f | grep -v "^[.+*]*$" | tail -3; echo "req rc=$?"
OPENSSL_CONF=/tmp/etc/openssl.cnf $O rsa -in /tmp/privkey.pem -out key.pem -passin pass:password 2>&1 | f; echo "rsa done"
OPENSSL_CONF=/tmp/etc/openssl.cnf $O x509 -in /tmp/cert.csr -out cert.pem -req -signkey key.pem -days 3653 -sha256 2>&1 | f
$O x509 -in cert.pem -noout -subject -dates 2>&1 | f
( OPENSSL_CONF=/tmp/etc/openssl.cnf $O s_server -accept 14433 -cert cert.pem -key key.pem -www >/tmp/srv.log 2>&1 & ); sleep 8
echo Q | OPENSSL_CONF=/tmp/etc/openssl.cnf $O s_client -connect 127.0.0.1:14433 -brief 2>&1 | f | grep -E "Protocol|Ciphersuite|Peer|CONNECTION|rror" | head -5
echo Q | OPENSSL_CONF=/tmp/etc/openssl.cnf $O s_client -connect 127.0.0.1:14433 -tls1_2 -brief 2>&1 | f | grep -E "Protocol|Ciphersuite|rror" | head -3
pkill -f s_server
for t in ed25519 ecdsa rsa; do qemu-mips -L $R -0 dropbearkey $R/usr/bin/dropbearmulti -t $t -f /tmp/hk_$t 2>&1 | f | grep -E "^(Public|Fingerprint|ssh-|ecdsa|Error|Generating)" | head -2; done
qemu-mips -L $R -0 dropbear $R/usr/bin/dropbearmulti -V 2>&1 | f | head -2
