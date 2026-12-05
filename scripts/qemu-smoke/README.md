# QEMU user-mode smoke tests

Run the image's MIPS binaries on an x86 box without flashing anything. The rootfs is extracted from a `.trx` (cut at the `hsqs` magic, then `unsquashfs`) into `/w/newroot`.

```
docker run --rm --user 0 -v $PWD:/w:Z alpine:3.20 sh -c 'apk add -q qemu-mips && sh /w/openssl-daemons.sh'
```

| Script | Covers |
|---|---|
| `openssl-daemons.sh` | OpenSSL 3.5 digests/ciphers/keygen, legacy provider (MD4), `hostapd -v`, `wpa_supplicant -v`, `openvpn --version` |
| `gencert-tls-dropbear.sh` | ASUS `gencert.sh` flow with `/rom/etc/openssl.cnf`, TLS 1.3 and 1.2 handshake with that cert, dropbear key generation |
| `openvpn-compat.sh` | openvpn 2.7 with configs shaped like ASUS libvpn's (cipher, comp-lzo, tls-auth, static key): the 2.4-compatible defaults |
| `dnsmasq-router.sh` | dnsmasq with the router-mode config `start_dnsmasq()` writes; DHCP and DNS over a veth pair (`--cap-add NET_ADMIN`) |
| `curl-https.sh` | curl/libcurl: HTTPS with the image's OpenSSL and CA bundle (TLS 1.3/1.2), bad-cert rejection, zlib (network needed) |
| `miniupnpd-config.sh` | miniupnpd loads and accepts the config `start_upnp()` writes |
| `lldpd-frames.sh` | lldpd + lldpcli on a veth pair with well-formed and malformed LLDP/CDP/SONMP frames (NG7 backports) |
| `avahi-mdns.sh` | avahi-daemon with an AiMesh node's config and ASUS aliases: startup, aliases, survives (qemu-user drops `IP_PKTINFO`, so the packet parser isn't covered) |
| `wireguard-tools.sh` | `wg` key generation, `wireguard.ko` present without vermagic, rc service (NG8; the kernel side only on the device) |
| `stubby-dot.sh` | stubby (DNS-over-TLS, NG13): config check, real DoT queries to 1.1.1.1 with strict authentication, wrong-hostname rejection. Needs network; skipped on images without stubby |
| `shim10-abi-test.c` | The OpenSSL 1.0 ABI as the prebuilt blobs use it (DT_NEEDED on `lib*.so.1.0.0` first). Cross-compile with the tree's toolchain, linking `libssl.so.1.0.0 libcrypto.so.1.0.0 libssl.so.3 libcrypto.so.3` in that order. Don't use `--unresolved-symbols=ignore-*`: on non-PIC MIPS that binds calls to address 0 |

None of this proves the image boots (kernel, nvram, radios, AiMesh). It only proves userspace loads and the crypto works.
