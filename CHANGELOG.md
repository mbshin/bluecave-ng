# Changelog

Firmware changes are in [mbshin/bluecave-asuswrt @ `bluecave-ng`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng). They're measured against the base **SWRT 5.2.9** (`993adeb230`, ASUS 384 GPL, kernel 3.10.104).

## [ng8-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng8-r5.2.9) — 2026-12-04 — NG8 (`bluecave-ng8` @ `e02e27921b`, features for router-mode users)

- **WireGuard server**: `wireguard.ko` from wireguard-linux-compat (built against the vendor 3.10.104 kernel, no kernel config change), `wg` from wireguard-tools v1.0.20260223, rc service `wireguard` driven by nvram `wgs_*` (off by default), peers from `/jffs/configs/wireguard/wg0.conf`. No web UI yet (`b6df0c83a`, `4f1838192`)
- **DNSFilter** ported from Merlin 384.14_x: per-device or global DNS redirection (firewall NAT rules, DoT blocking, dnsmasq), page under the menu (`3f0912359`, `e02e27921`)
- **Merlin user hooks**: the remaining 384 `/jffs/configs` overrides and `/jffs/scripts` postconf/event hooks (accounts, hosts, UPnP, SNMP, PPTP, IGMP proxy, quagga, Tor, mcpd, avahi/afpd, IPsec, fstab, `qos-start`, `update-notification`) (`34ceb5b1c`)
- **Tools → Other Settings** page: TCP connection limit and TCP/UDP conntrack timeouts, applied live via a new `restart_conntrack` service; Asusnat tunnel switch (`8e4ef7c17`)

## [ng7-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng7-r5.2.9) — 2026-12-03 — NG7 (`bluecave-ng7` @ `1c8077d837`; includes NG5 and NG6)

- **lldpd 0.9.8** upstream fixes: CVE-2020-27827 and further TLV memory leaks, SONMP heap over-read CVE-2021-43612, CDP address over-read CVE-2023-41910 (`3112dac9e`..`d6f97ee23`)
- **avahi 0.7** (mDNS, runs on nodes) upstream avahi-core/avahi-common fixes: legacy-unicast reflection CVE-2017-6519, the 2023 reachable-assertion DoS bugs (CVE-2023-38469..38473), wide-area spoofing CVE-2024-52615 and query-id randomization, rdata/TXT/name bounds checks and later 2025–2026 parser hardening (42 commits, up to `1c8077d837`)

## NG6 (`bluecave-ng6`, hostapd/wpa_supplicant; released in ng7-r5.2.9)

- **wpa_supplicant** CVE-2018-14526: ignore unauthenticated encrypted EAPOL-Key data (`38df1d7b6`)
- **hostapd** CVE-2019-16275: silently ignore management frames from an unexpected source address (`550c50f87`)

## NG5 (`bluecave-ng5`, kernel; released in ng7-r5.2.9)

- **Kernel 3.10.104 + upstream 3.10.105–3.10.108 stable fixes** (`866302fbb9`; version string kept at 3.10.104 for the prebuilt Lantiq modules)
- **SegmentSmack** CVE-2018-5390 (`de9360d473`), **FragmentSmack** CVE-2018-5391 (`8e0b98cdd0`)
- **FragAttacks** Wi-Fi fixes for the mac80211 station (backhaul) path: CVE-2020-24586/24587/24588/26139/26147 (`591603fd26`)

## [ng4-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng4-r5.2.9) — 2026-12-02 — NG4 (`bluecave-ng4` @ `2357dbb80f`)

- **sqlite 3.7.2 → 3.42.0** (`cc613318e5`)
- **busybox security fixes** from Merlin's 1.25.1 (`97a5c0ce00`, `3c50aa8706`, `8cc7314d9a`, awk shims): udhcp CVE-2018-20679/CVE-2019-5747, awk 2021 CVEs, lineedit CVE-2017-16544, bunzip2/gunzip, host-name escaping
- **openvpn 2.4.7 → 2.7.9** (`d07745a55f`) with 2.4-compatible defaults for ASUS's prebuilt `libvpn` (compat-mode 2.4.7, static-key allowed, OpenSSL legacy provider); libcap-ng added

## [ng3-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng3-r5.2.9) — 2026-12-01 — NG3 (`bluecave-ng3` @ `5122e5a685`)

- **curl 7.67.0 → 8.17.0** (`5c0aebc118`, `cdf4eaeca7`): SONAME stays `libcurl.so.4` for the prebuilt blobs; 8.x's new mqtt/ipfs/websockets kept off.
- **zlib 1.2.5 → 1.3.2** (`a0d260ede0`): CVE-2018-25032, CVE-2022-37434.
- **miniupnpd 1.9 → 2.3.11** (`2548110c9f`): router mode only. Merlin's NVIDIA GeForce NOW / Aura extensions not compiled (they forward unvalidated SOAP strings).

## [ng2-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng2-r5.2.9) — 2026-12-01 — NG2 (`bluecave-ng2` @ `23f4f72622`)

- **dnsmasq 2.84 → 2.93** (`fe326466e6`, `23f4f72622`), taken from Asuswrt-Merlin. Merlin's `exit(0)` after a failed DNS reply send is removed (it let a send error kill dnsmasq). Only runs in router mode; on an AiMesh node dnsmasq isn't started.
- Running on the author's Blue Cave since 2026-12-01 (AiMesh node).

## [ng1-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng1-r5.2.9) — 2026-12-01 — firmware (`bluecave-ng-ossl35` @ `6616bb1db3`)

> ⚠️ **Experimental, tested on one unit.** Image `3.0.0.4_BLUECAVE_NG1_R5.2.9_30001-g6616bb1.trx`, sha256 `9923d5b1e0dcd108f537fb9a1b9bf26e0a649ea55f939c06bad94c966aa7effa`. Trial-booted on the author's Blue Cave (AiMesh node, wired backhaul): 35 h without crashes, wired backhaul held, Wi-Fi clients on 2.4 and 5 GHz. The 5 GHz start failure of the first trial is fixed (`9168c9d4e7`). Untested: router mode, USB, VPN server, web UI upgrade. Use the one-shot trial boot in [docs/FLASHING.md](docs/FLASHING.md).

### Security updates

- **dropbear (SSH server) 2019.78 → 2026.94** (`9923cbafb5`)
  - Seven years of upstream fixes, including CVE fixes in key exchange, scp and channel handling.
  - Taken from Asuswrt-Merlin with Merlin's `localoptions.h`: 3 auth tries, per-IP unauthenticated connection limits, SFTP via Entware's `/opt/libexec/sftp-server`.
  - Build rule now links `libnvram`/`libshared` (Merlin patches) and uses `-O2` and `IGNORE_SPEED=1`.
  - Merlin's `IS_PTCSRV_LOCKED` pre-check and `asus_openssl_crypt` fallback are gated off (`10681c21c6`). SWRT 5.2.9's libptcsrv and libshared don't have them. Behaviour matches the previous 2019.78 build.
- **SSH service (`rc/ssh.c`) rework** (`9923cbafb5`)
  - Host keys are **kept in `/jffs/.ssh/`** (they survive reboots and upgrades) instead of nvram.
  - **ed25519** host key added. **DSS removed**, because modern dropbear no longer supports it.
  - **Multiple authorized keys**: separate them with `>` in the web UI field.
  - Invalid `sshd_port` values fall back to port 22; SSH stays on (`f7b396110d`, after review).
  - Existing nvram RSA/ECDSA host keys are migrated to `/jffs/.ssh` (mode 0600), so clients don't see a new host key. Key generation and symlink results are checked, with a RAM fallback if `/jffs` isn't usable (`f7b396110d`).
  - **TCP/agent forwarding is now off by default** (`-j -k`). Turn it on with `sshd_forwarding=1`.
  - `authorized_keys` is written with mode `0600` (was `0700`).
  - "LAN only" mode **still binds to the LAN IP** (SWRT behaviour). Merlin removed that and relies on the firewall.
- **OpenSSL 3.5.9 added, not turned on yet** (`d2a52749e2`, `2bae6f2d0`)
  - New build option `OPENSSL35=y` → `RTCONFIG_OPENSSL35` → `openssl-3.5`, configured with `--api=1.1.1 no-async no-tests no-docs`, devrandom seeding, ChaCha preferred over GCM (good for a CPU without AES acceleration).
  - Installs `libcrypto.so.3`, `libssl.so.3`, `/usr/sbin/openssl` and `ossl-modules/legacy.so`.
  - **The Blue Cave still builds with OpenSSL 1.0.2u by default.** 52 prebuilt ASUS/Lantiq binaries need OpenSSL 1.0, so 3.5 stays off until a compatibility layer exists. See [docs/OPENSSL-ABI.md](docs/OPENSSL-ABI.md).
  - Imported Merlin's `openssl10-compat` and `openssl11-compat` shims as a starting point, with CFLAGS adapted for gcc 4.8. **They won't be used as-is**, because they exit on uClibc. A Blue Cave-specific shim is planned.

- **Blue Cave OpenSSL 1.0 compatibility shim** (`9bdc2e04ee`, inactive until `OPENSSL35=y`)
  - `libcrypto.so.1.0.0`/`libssl.so.1.0.0` linked to OpenSSL 3.5. Same-name symbols resolve from 3.5. The 36 removed symbols are implemented. A build-time check covers all 151 symbols the non-Wi-Fi blobs import.
  - Replaces Merlin's shim, which exits on uClibc.

### OpenSSL 3.5 turned on (branch `bluecave-ng-ossl35`)

- `OPENSSL35=y` in the BLUECAVE flags (`9e865d9d14`) and the missing Kconfig choice `RTCONFIG_OPENSSL35` (`b06e8905b2`; without it kconfig silently dropped the option and the build used 1.0).
- Shim: exports `SSLv3_method`/`SSLv3_server_method` mapped to TLS (`16f7201223`); no stack protector (uClibc 0.9.33 has no SSP) and `-z defs` (`5f3d09f4d1`).
- `openssl-3.5/libcrypto.so` and `libssl.so` are linker scripts that add the 1.0 shims `AS_NEEDED`, so `rc` and others link with prebuilt 1.0 objects and blobs (`8b067b68ad`).
- openvpn depends on the selected OpenSSL instead of `openssl-1.0`, and its configure is told `EVP_PKEY_id` exists (a macro in 3.x); incremental rebuilds restore the real `.so` symlinks first (`83a70cb3e0`).
- **`libatomic.so.1` installed**: `libcrypto.so.3` needs it on MIPS32; without it libcrypto, and with it `rc`, `httpd` and the Wi-Fi daemons, would fail to load (`9cf827ad65`).
- Result: `rc` links `libcrypto.so.3` + the 1.0 shim; `httpd`, `openvpn`, and the source-built `hostapd`/`wpa_supplicant` 2.6 link 3.5 only; prebuilt AiMesh/VPN blobs (`cfg_client`, `libvpn`, `libamas-utils`) load the shims.

### Build

- Images are labelled **`BLUECAVE_NG<n>_R5.2.9-g<sha>`** (`6616bb1db3`; `BLUECAVE_NG_VER`, default 1), so they're distinguishable from plain SWRT.

### Wi-Fi

- **5 GHz on an AiMesh node** (`9168c9d4e7`): on an RE node SWRT's prebuilt `lantiq-wave.o` passes a fixed 5 GHz channel. The first trial got DFS channel 60 with 802.11h off, so `hostapd` couldn't start 5 GHz. `fapi_wlan_wave_radio_set` now uses `channel=acs_sta_mode` (follow the uplink) whenever `re_mode=1` or `sw_mode=2`, as the official firmware does.

### Removed

- Upstream **test/demo private keys** in OpenSSL 3.5 (`apps/*.pem`, `test/**`, `demos/**`) and dropbear's bundled libtomcrypt (`test*/*.key`), 285 files. The build doesn't use them, and GitHub push protection blocks them.

### Size of change

| Component | Files | Lines |
|---|---|---|
| openssl-3.5 (new) | 5,497 | +1,746,068 |
| dropbear | 565 | +47,767 / −56,803 |
| openssl10/11-compat (new) | 12 | +2,395 |
| Build system + `rc/ssh.c` | 4 | +155 / −21 |

## [Unreleased] — this repo (`bluecave-ng`: tooling and docs)

### Added
- **`scripts/trial-boot.sh`** (guarded one-shot trial boot, dry run by default), **`scripts/trial-capture.sh`** (periodic node snapshots and syslog during a trial), **`scripts/remote-build.sh`** (exact-commit build + checks on a LAN box), **`release.yml`** (draft GitHub release with checksums and loader check).
- **`scripts/elfcheck.py`**: static loader check of a rootfs (missing DT_NEEDED, unresolved symbols), for diffing against a known image.
- **`scripts/qemu-smoke/`**: QEMU user-mode tests of an image's MIPS binaries, including a program that exercises the OpenSSL 1.0 ABI the way the prebuilt blobs do.
- **Docs**: A/B bank analysis and the one-shot trial-boot procedure (FLASHING.md), independent pre-flash review (REVIEW-STEP1.md), fast local builds on an x86 box (BUILD.md).
- **GitHub Actions firmware build** (`.github/workflows/build.yml`): manual dispatch (repo/ref/target), `.trx` and build-log artifacts, error summary on failure.
- **Docker build environment**: Ubuntu 18.04 amd64 with i386 libs and a git identity. Source lives in a case-sensitive Docker volume. Has a concurrency guard.
- **Router tools**: `router-survey.sh` (read-only hardware/firmware report) and `router-backup.sh` (resumable, size-verified dump of every MTD partition plus SHA256SUMS). Validates router-supplied fields and keeps the SSH mux socket in `~/.ssh/cm`.
- **Docs**: research, phased plan, build guide, package inventory against Merlin, OpenSSL ABI analysis, router/NAND notes, work log.

## Planned

- Second trial boot with the 5 GHz fix; then a longer soak (clients, both backhauls, web UI) before any release
- Web UI on an AiMesh node shows *AiMesh router detect*: check against the official firmware
- dnsmasq 2.84 → 2.93, curl 7.67 → 8.x, miniupnpd 1.9 → 2.3, zlib 1.2.5 → 1.3, openvpn 2.4 → current
- Port Merlin `384.14_x` rc/httpd/web UI fixes, add WireGuard (wireguard-linux-compat on 3.10)
- Kernel 3.10 CVE backports
