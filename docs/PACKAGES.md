# Package Inventory: SWRT 5.2.9 vs Merlin NG

_Collected 2026-11-27, updated 2026-12-31 (NG24). SWRT versions come from the local tree (`release/src/router/`, shared by `src-lantiq` through a symlink). Merlin versions come from `RMerl/asuswrt-merlin.ng@main` (tag 3006.102.9 era)._

| Package | SWRT 5.2.9 (Blue Cave) | Merlin NG `main` | Gap | Priority |
|---|---|---|---|---|
| **OpenSSL** | **1.0.2u-fips (Dec 2019)** → 3.5.9 (NG1) → **3.5.10 (NG18)** | **3.5.9** (Sep 2026). 1.1 and compat shims also in tree | EOL since 2019, many CVEs | **P0** |
| **dnsmasq** | 2.84 → **2.93 (done, NG2 `fe326466e6` + `23f4f72622`)**; upstream master `6aee2a4` since NG18 | 2.93 | Router mode only; Merlin's `exit(0)` on send failure removed | ~~P0~~ |
| **dropbear** | 2019.78 → **2026.94 (done, commit 9923cbafb)** → **2026.95 (NG24)** | 2026.94 | Several CVEs, no ed25519, old ciphers | ~~P0~~ |
| **curl** | 7.67.0 → **8.17.0 (NG3)** | 8.17.0 | Dozens of CVEs | ~~P1~~ |
| **miniupnpd** | 1.9 → **2.3.11 (NG3)** | 2.3.11 (plus `miniupnpd-igdv2`) | Router mode only. Don't build with `--nvgfn`/`--aurasync`: Merlin's code passes unvalidated SOAP strings to those handlers | ~~P1~~ |
| openvpn | 2.4.7 → **2.7.9 (NG4)** → **2.7.10 (NG21)** | 2.7.9 | Built with 2.4-compatible defaults (compat-mode 2.4.7, static-key allowed, OpenSSL legacy provider) so ASUS's prebuilt `libvpn` configs keep working | ~~P1~~ |
| zlib | 1.2.5 → **1.3.2 (NG3)** | 1.3.2 | CVE-2018-25032, CVE-2022-37434 | ~~P1~~ |
| busybox | 1.25.1 + **Merlin's security patches (NG4)** | 1.25.1 (with Merlin patches) | udhcp, awk, lineedit, bunzip2/gunzip CVEs | ~~P2~~ |
| sqlite | 3.7.2 → **3.42.0 (NG4)** → **3.54.1 (NG18**, no FTS/R-Tree) | 3.42.0 | Mostly local exposure | ~~P2~~ |
| lighttpd | 1.4.39 + **NG14 backports** (CVE-2018-19052, escaping, header use-after-free, webdav) | 1.4.39 | Can't upgrade: prebuilt AiCloud modules depend on its structs | ~~P3~~ |
| libevent | 2.0.21 | 2.0.21 | Same. On a node only lldpd links it (event core, no evdns) | — |
| pcre | 8.31 → **8.45 (NG14)** | 8.31 | Only lighttpd/AiCloud link it; not running on a node | ~~P3~~ |
| samba | 3.0.33 → **3.6.25 (NG15**, Merlin's patched tree + CVE-2017-2619, 2016-2123/2125, 2022-32742 backports; SMB2; NTLMv1 off) / 3.5.8 (libsmbclient for AiCloud) | 3.5.8 / 3.6.x | Only if USB sharing is used | ~~P3~~ |
| iptables | 1.4.21 | 1.4.x / 1.8.11 | Keep 1.4.x (kernel 3.10) | — |
| libxml2 | 2.7.7 → **2.13.9 (NG14)**, same `libxml2.so.2` | (in tree) | 2.14+ changes the soname | ~~P3~~ |
| mbedtls | 2.6.0 | (not listed) | Used by what? Check | P2 |
| hostapd / wpa_supplicant | 2.6 (Intel UGW-patched, built from `hostapd-2.6`) | Broadcom: not used | Built from source here (on OpenSSL 3.5 since NG1). **NG6:** upstream fixes for CVE-2018-14526 and CVE-2019-16275. SAE/EAP-pwd/P2P CVEs don't apply (not built); WPS UPnP not enabled | ~~P1~~ |
| **kernel** | 3.10.104 (vendor) | n/a | Can't move (binary Wi-Fi/datapath blobs). **NG5:** upstream 3.10.105–108 stable fixes, SegmentSmack, FragmentSmack, FragAttacks (mac80211 station path) | ~~P1~~ |
| **lldpd** | 0.9.8 (ASUS: `-s hostname`, bridge fix) | n/a | Runs on every AiMesh node. **NG7:** upstream fixes backported (CVE-2020-27827, CVE-2021-43612, CVE-2023-41910); not upgraded because AiMesh uses `lldpcli` and ASUS's `-s` clashes with upstream | ~~P1~~ |
| **avahi** | 0.7 (ASUS: CNAME aliases, loopback) | n/a | mDNS, runs on nodes. **NG7:** 42 upstream avahi-core/common fixes backported (CVE-2017-6519, 2023 DoS bugs, CVE-2024-52615, parser bounds) | ~~P1~~ |
| expat / jansson / libgcrypt | 2.0.1 / 2.7 / 1.5.1 | | expat only via avahi's local service files; jansson only lldpd (local JSON); libgcrypt only netatalk (USB, not running on a node) | — |
| DNS-over-TLS | absent → **NG13**: getdns 1.7.3 (stub-only, static) with stubby 0.4.3, libyaml 0.2.5, on OpenSSL 3.5; only `/usr/sbin/stubby` installed (~150 KB in the image) | Merlin 384: getdns 1.5.2, stubby 0.3, libyaml 0.2.1 | Router mode only | — |
| busybox ntpd | off → **NG13**: `CONFIG_NTPD` + server support for the LAN NTP server (router mode); ntpclient still does the router's own sync | Merlin 384: busybox ntpd | | — |
| WireGuard | absent → **NG8**: wireguard-linux-compat module + wireguard-tools v1.0.20260223 | `wireguard-tools` 1.0.20210914 (plus kernel module on newer kernels) | Module built out of tree against the vendor 3.10.104 kernel; rc server via nvram `wgs_*`, no web UI yet. Module load and interface checked on the device; no handshake test yet | Feature |
| dbus | 1.8.8 → **1.14.10 (NG18**, with the 1.16.4 security fixes; 1.16.6 fixes in **NG24**) | | Used by bluetoothd and avahi | ~~P2~~ |
| BlueZ | 5.41 **prebuilt** binaries (source in tree) | | Only for ASUS app setup; off after setup since NG18 (`ng_bt_keep`). Can't switch to the source: the ASUS AQIS BLE-setup code (`profiles/aqis/bleencrypt`) bluetoothd needs isn't in the GPL tree (NG21 check) | — |
| minidlna (+ libexif, flac, libid3tag, ffmpeg) | 1.2.1 → **1.3.3 (NG18)**, libexif 0.6.26, flac 1.4.3 | | USB media server, off by default since NG17 | ~~P2~~ |
| ncurses / socat | 6.0 → **6.6**, 1.7.3.2 → **1.8.1.3 (NG18)** | | | — |
| smartdns | static prebuilt → **built from source (NG19)**, certificate checks after NTP | | Router mode | ~~P2~~ |
| expat / curl | 2.0.1 → **2.11.0**, 8.17.0 → **8.23.0 (NG17)** → curl **8.24.0 (NG24)** | | | ~~P1~~ |

## Porting reference: Merlin 384 branches

Merlin still has the legacy branches `384.4_x`, `384.7_x`, `384.13_x` and `384.14_x` (last commit 2020-04-21). Those **share the ASUS 384 code base with the Blue Cave**, so their `rc`/`httpd`/`www` changes apply much more cleanly than code from 3006. Suggested approach:

1. **Packages (Phase 3):** take the newest versions from Merlin `main`.
2. **rc/httpd/web UI (Phase 4):** cherry-pick from `384.14_x` first, then backport selected newer fixes from `main`.

## Toolchain risks for P0 packages

- **OpenSSL 3.5** needs C99 and atomics. gcc 4.8 is fine. uClibc 0.9.33 has no `getrandom()`, but OpenSSL falls back to `/dev/urandom`. Check the size: libcrypto 3.x is about 4 MB, so check free space in the rootfs.
- **dropbear 2026.x** should build. Turn on ed25519 and turn off legacy ciphers.
- **dnsmasq 2.93** built as a drop-in (Merlin tree, flags `-DASUSWRT -std=gnu99 -DNO_GMP`). Don't take Merlin's `exit(0)` after "failed to send packet" in `forward.c`: it makes dnsmasq killable by send errors.
- **Moving off 1.0.2 breaks the ABI:** everything linking libssl/libcrypto has to be rebuilt (httpd, openvpn, curl, wget, aaews, etc.). Watch for **prebuilt binaries** in the tree that link OpenSSL 1.0 (`ldd`/`readelf -d` on `prebuild/` blobs), because those can't be rebuilt.

## OpenSSL migration: findings (2026-11-27)

**How the build picks OpenSSL**
- SWRT `release/src/router/Makefile:441`: `RTCONFIG_OPENSSL11=y` → `openssl-1.1`, `RTCONFIG_OPENSSL10=y` → `openssl-1.0`. This is set from `OPENSSL=11` / `OPENSSL11=y` in the model flags (`src-lantiq/Makefile:1104`).
- The `BLUECAVE` flags in `src-lantiq/target.mak:464` don't set OPENSSL11, so it **defaults to 1.0**. **The SWRT tree has no `openssl-1.1` directory.**
- The flags include `HTTPS=y OPENVPN=y VPNC=y SSH=y BWDPI=y`, so httpd, openvpn and Trend Micro DPI all link OpenSSL.

**How Merlin `main` does it** (`release/src/router/Makefile:842-847, 3878-3935`)
- A third option, `RTCONFIG_OPENSSL35=y` → `openssl-3.5`, configured with `--api=1.1.1 no-async no-tests no-docs no-aria no-sm2 no-sm3 no-sm4 --with-rand-seed=devrandom`, `-ffunction-sections -Wl,--gc-sections`.
- It installs `libcrypto.so.3`, `libssl.so.3`, `/usr/sbin/openssl` and `ossl-modules/legacy.so`.
- **`openssl11-compat`**: a shim that keeps the 1.1 SONAMEs and symbol versions and forwards only the APIs in `libcrypto.map`/`libssl.map` to 3.5. It's for vendor prebuilt blobs.
- **`openssl10-compat`**: the same idea for the **1.0.0 SONAMEs**. It was built for Trend Micro HNS prebuilt payloads. **This is directly relevant to the Blue Cave (`BWDPI=y`, Trend Micro blobs linked against OpenSSL 1.0).**

**Proposed path**
1. Copy `openssl-3.5/`, `openssl10-compat/` and the Makefile rules from Merlin `main` into the fork. Add `OPENSSL35` handling to `src-lantiq/Makefile` save_src_config.
2. Run the prebuilt scan (`out/openssl-linked.txt`) and list the **symbols** each 1.0-linked blob imports (`readelf --dyn-syms`). Compare them with `openssl10-compat/*.map` and add any missing forwards.
3. Fix the open-source code in the tree that uses removed 1.0 APIs (opaque structs since 1.1: `EVP_CIPHER_CTX`, `HMAC_CTX`, `RSA`, and so on). Merlin's 384.14_x and main versions of `httpd`, `rc` and `openvpn` already have these fixes.
4. Fallback if a blob can't be shimmed: drop that feature (for example `BWDPI=n`) instead of keeping OpenSSL 1.0.

### Prebuilt OpenSSL consumers (scan in progress, `out/openssl-linked.txt`)

| Blob | Links | Matters? |
|---|---|---|
| `src/router/libvpn/prebuild/libvpn.so` | libcrypto/libssl **1.0.0** | **Yes.** ASUS VPN (VPN Fusion / vpnc). Check its imported symbols against `openssl10-compat/*.map` |
| `src/router/APP-IPK/DM-ipk/.../dm2_nzbget` | 0.9.8 | No. Optional Download Master package that's already broken (no 0.9.8 on the device) |
