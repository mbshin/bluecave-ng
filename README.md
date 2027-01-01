# Blue Cave NG

Maintained, security-updated firmware work for the end-of-life **ASUS Blue Cave** router (Intel/Lantiq **GRX350** + **WAVE500** Wi-Fi).

ASUS stopped updating the Blue Cave in 2021 (last release `3.0.0.4.384.46630`). It ships **OpenSSL 1.0.2u (2019)**, **dropbear 2019.78**, **dnsmasq 2.84** and a vendor **Linux 3.10** kernel. This project builds on the [SWRT Blue Cave firmware](https://github.com/SWRT-dev/bluecave-asuswrt) and brings in current packages and fixes from [Asuswrt-Merlin](https://github.com/RMerl/asuswrt-merlin.ng). Wi-Fi and AiMesh are kept working.

> ⚠️ **Experimental. Tested on one Blue Cave only.** Flashing custom firmware can brick your router. Before you flash anything, read [docs/ROUTER.md](docs/ROUTER.md) and [docs/FLASHING.md](docs/FLASHING.md): take a full NAND backup (including the **Wi-Fi calibration partition**) and use the one-shot trial boot described there, not the web UI upgrade.

## Releases

> **Known issue in ng17-r5.2.9 to ng24-r5.2.9:** the Health page's 5-minute sampler reads the Wi-Fi chip temperature. If a radio is being restarted at that moment, the vendor Wi-Fi firmware crashes. It usually recovers, but on 2026-12-26 the author's unit stalled after two such crashes; it then dropped off the network several times until it was rebooted on 12-31. **Workaround:** turn the sampler off in *Tools → Health*, or over SSH: `nvram set health_enable=0; nvram commit; service restart_health`. This survives a reboot. **Fixed in [ng25-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng25-r5.2.9).** Details: [HANDOFF](docs/HANDOFF.md).

Download from [Releases](https://github.com/mbshin/bluecave-ng/releases). Each release has the `.trx`, `SHA256SUMS`, the static loader check, the QEMU test log and the build log.

| Release | Contents | Tested (author's unit: AiMesh node, wired backhaul) |
|---|---|---|
| [**ng25-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng25-r5.2.9) (latest) | ng24 + **NG25**: Health page no longer crashes the Wi-Fi firmware; automatic reboot when the Wi-Fi recovery fails | 6 h clean, permanent on the author's unit since 2027-01-01; release image compared file by file with the trialled one. Not tested: the automatic reboot on the device |
| [**ng24-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng24-r5.2.9) | ng23 + **NG24**: dropbear 2026.95, curl 8.24.0, dbus and libid3tag security fixes, 4 kernel backports | 1 h clean; on the author's unit 2026-12-11 to 2026-12-31. Stalled on 2026-12-26: see the known issue above |
| [**ng23-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng23-r5.2.9) | ng20 + **NG21**: Bluetooth KNOB mitigation, 101 kernel commits, openvpn 2.7.10; **NG22**: 101 kernel commits, bridge netfilter off in AP/node modes; **NG23**: last kernel records with a safe 3.10 fix | NG21 1 h 30 min clean; NG22 6 h clean; NG23 48 min clean; release image compared file by file with the trialled one |
| [**ng20-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng20-r5.2.9) | ng17 + **NG18**: 32 kernel backports, OpenSSL 3.5.10, dbus 1.14, Bluetooth off after setup, uClibc resolver fixes, minidlna 1.3.3 and media libraries, sqlite 3.54.1, dnsmasq master; **NG19**: conntrack helpers as modules, hostapd/wpa_supplicant and busybox tar fixes, smartdns from source with certificate checks; **NG20**: 23 kernel backports (TCP/IP, BlueBorne and other L2CAP) | NG18 1 h 5 min clean; NG20 1 h 50 min clean, then permanent |
| [**ng17-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng17-r5.2.9) | ng14 + **NG15**: settings backup/restore, Health page, DNS ad-blocking, samba 3.6, WireGuard client IPv6 and port forwards; **NG16**: SSH and kernel hardening, softcenter and AiCloud removed, samba page, per-device traffic; **NG17**: expat 2.11, curl 8.23, busybox/libevent/lldpd/samba fixes, router's own DNS via dnsmasq, no Time Machine, media server off by default, avahi fix | NG17 permanent on the author's unit (3 h 37 min clean before commit); image compared file by file with the trialled one. Router-mode and USB features tested off-device only |
| [**ng14-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng14-r5.2.9) | ng12 + **NG13**: web UI login bypass closed (router mode), more security fixes, LED schedule, NTP server, DHCP options, DNS-over-TLS; **NG14**: fewer open ports on a node, WireGuard client, SSH brute-force protection, syslog settings, pcre/libxml2 updates, lighttpd/samba backports. Printer sharing off until enabled; IFTTT/Alexa linking no longer works | NG13 trial ~1 h, NG14 trial running (released at 1 h 43 min clean); image compared file by file with the trialled one (code identical). Router-mode features QEMU/container-tested only |
| [**ng12-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng12-r5.2.9) | ng11 + **release link on the Firmware Upgrade page** instead of ASUS's Upgrade dialog (which could only fail on NG) | Permanent on the author's unit since 2026-12-06; released at 1 h 28 min clean (6 h check running); release image compared with the trialled one (code identical). Not tested: the page in a browser |
| [**ng11-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng11-r5.2.9) | ng10 + **QR codes** for WireGuard client configs (scan with the WireGuard phone app) | Permanent on the author's unit since 2026-12-05; 6 h check clean; release image compared with the trialled one (code identical). Not tested: the QR code in a browser, a WireGuard handshake, router mode |
| [**ng10-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng10-r5.2.9) | NG8 + **WireGuard web page** (VPN → WireGuard: clients, router-generated keys, downloadable configs; NG9), **safe update check** against this project's releases (verified TLS, nothing sent) and **web UI / AiMesh firmware upgrade disabled** (NG10) | Permanent on the author's unit since 2026-12-05; NG9 6 h trial clean; update check and upgrade refusal checked on the device; QEMU tests in the release workflow. Not tested: the WireGuard page in a browser, a WireGuard handshake, router mode |
| [**ng8-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng8-r5.2.9) | NG7 + **WireGuard server** (module + `wg`, nvram-driven, off by default), **DNSFilter**, remaining **Merlin user hooks**, **Tools → Other Settings** page; for router-mode users | Permanent on the author's unit 2026-12-04 to 2026-12-05 after a clean 6 h trial; WireGuard module/interface checked on the device. Not tested: WireGuard handshake, router mode, new pages in a browser |
| [**ng7-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng7-r5.2.9) | NG4 + **kernel** 3.10.105–108 stable fixes, SegmentSmack/FragmentSmack, FragAttacks; **hostapd/wpa_supplicant** CVE fixes; **lldpd** and **avahi** upstream security fixes (backported) | Permanent 2026-12-03 to 2026-12-04 (~1 h 55 min capture clean, then replaced by the NG8 trial). Backhauls, lldpd neighbors and mDNS checked on the device |
| [**ng4-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng4-r5.2.9) | NG3 + **openvpn 2.7.9** (2.4-compatible defaults), **sqlite 3.42.0**, busybox security fixes | Running permanently since 2026-12-02; openvpn starts on the device. VPN server, dnsmasq, miniupnpd only run in router mode: QEMU-tested |
| [**ng3-r5.2.9**](https://github.com/mbshin/bluecave-ng/releases/tag/ng3-r5.2.9) | NG2 + **curl 8.17.0**, **zlib 1.3.2**, **miniupnpd 2.3.11** | Running permanently since 2026-12-01; HTTPS with curl 8.17 checked on the device. miniupnpd only runs in router mode: QEMU-tested |
| [ng2-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng2-r5.2.9) | NG1 + **dnsmasq 2.84 → 2.93** | Ran permanently 2026-12-01 (now the fallback bank). dnsmasq only runs in router mode: QEMU-tested, not on hardware |
| [ng1-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng1-r5.2.9) | SWRT 5.2.9 + **OpenSSL 3.5.9** (1.0 compatibility shim) + **dropbear 2026.94** + 5 GHz repeater fix | 35 h: stable, wired backhaul held, Wi-Fi clients on 2.4 and 5 GHz |

Not tested in any release: router mode, USB, VPN server, upgrading through the web UI. The web UI shows the version as `…BLUECAVE_NG<n>_R5.2.9-g<commit>`.

### Router-mode features (NG8 and later, all off by default)

- **WireGuard server**: since ng10, set it up in the web UI under **VPN → WireGuard** (add a client, *Apply*, then open its *Config* to copy or download it). Over SSH instead, the router makes its own key pair on first start:
  ```sh
  nvram set wgs_enable=1 wgs_addr=10.6.0.1/24 wgs_port=51820; nvram commit
  mkdir -p /jffs/configs/wireguard        # one [Peer] block per client (wg setconf format)
  printf '[Peer]\nPublicKey = <client-public-key>\nAllowedIPs = 10.6.0.2/32\n' > /jffs/configs/wireguard/wg0.conf
  service restart_wireguard
  nvram get wgs_pub                       # server public key for the client
  ```
  Client: `Address = 10.6.0.2/32`, endpoint = the router's WAN address (or DDNS name) port 51820, `AllowedIPs = 10.6.0.0/24` plus your LAN, or `0.0.0.0/0` for all traffic. The firewall opens the port and NATs tunnel traffic to the WAN. Not yet tested with a real peer; reports welcome.
- **Firmware updates** (ng10+): *Administration → Firmware Upgrade → Check* tells you when a newer Blue Cave NG release exists; install it with the trial boot ([docs/FLASHING.md](docs/FLASHING.md)). Upgrading from the web UI is disabled.
- **DNSFilter**: web UI → *LAN* → *DNSFilter*.
- **Tools → Other Settings**: TCP connection limit and conntrack timeouts.
- **Merlin user scripts**: `/jffs/scripts/*` and `/jffs/configs/*` hooks as in Asuswrt-Merlin 384 (turn on *Administration → System → Enable JFFS custom scripts and configs*).

## Repositories

| Repo | Contents |
|---|---|
| **this repo** | Docs, Docker build environment, build, check, trial-boot and release scripts |
| [mbshin/bluecave-asuswrt](https://github.com/mbshin/bluecave-asuswrt) | Firmware source: a fork of SWRT-dev/bluecave-asuswrt. Branches: [`bluecave-ng8`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng8) = NG8 (released), [`bluecave-ng9`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng9) = NG9 (WireGuard web page; released in ng10), [`bluecave-ng10`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng10) = NG10 (released), [`bluecave-ng11`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng11) = NG11 (released), [`bluecave-ng12`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng12) = NG12 (released), [`bluecave-ng13`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng13) = NG13 (security fixes, LED schedule, NTP server, DHCP options, DNS-over-TLS; released as ng14), [`bluecave-ng14`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng14) = NG14 (fewer node ports, WireGuard client, SSH brute-force protection, syslog settings, USB package updates; released as ng14), [`bluecave-ng15`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng15) = NG15 (backup/restore, health page, ad-blocking, samba 3.6, WireGuard client IPv6 and port forwards, signed releases; released as ng17), [`bluecave-ng16`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng16) = NG16 (SSH and sysctl hardening, softcenter and AiCloud removed, samba page, per-device traffic, opt-in WPA3; released as ng17), [`bluecave-ng17`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng17) = NG17 (expat, curl, busybox, libevent, lldpd, samba fixes; own DNS via dnsmasq; media server off, no Time Machine; avahi fix; released as ng17-r5.2.9), [`bluecave-ng18`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng18) = NG18, [`bluecave-ng19`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng19) = NG19, [`bluecave-ng20`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng20) = NG20 (released as ng20-r5.2.9 with NG18 and NG19), [`bluecave-ng21`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng21) = NG21, [`bluecave-ng22`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng22) = NG22, [`bluecave-ng23`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng23) = NG23 (released as ng23-r5.2.9 with NG21 and NG22), [`bluecave-ng24`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng24) = NG24 (released as ng24-r5.2.9), [`bluecave-ng25`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng25) = NG25 (released as ng25-r5.2.9), [`bluecave-ng7`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng7) = NG7 (released; includes NG5 [`bluecave-ng5`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng5) and NG6 [`bluecave-ng6`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng6)), [`bluecave-ng4`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng4) = NG4, [`bluecave-ng3`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng3) = NG3, [`bluecave-ng2`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng2) = NG2, [`bluecave-ng-ossl35`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng-ossl35) = NG1, [`bluecave-ng`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng) = dropbear/SSH work on OpenSSL 1.0 |

## Status

| Area | State |
|---|---|
| Research, hardware survey, NAND layout | ✅ Done ([RESEARCH](docs/RESEARCH.md), [ROUTER](docs/ROUTER.md)) |
| Docker build environment (Apple Silicon and x86) | ✅ Done ([BUILD](docs/BUILD.md)) |
| Baseline build of SWRT 5.2.9 | ✅ Builds green on CI |
| **dropbear 2019.78 → 2026.94** (2026.95 since NG24) | ✅ Since NG1, running on the device |
| **OpenSSL 1.0.2u → 3.5.9** (3.5.10 since NG18) | ✅ Since NG1. Prebuilt 1.0 blobs run through a compatibility shim ([OPENSSL-ABI](docs/OPENSSL-ABI.md)). Static loader check, QEMU smoke tests and device trials passed |
| **dnsmasq 2.84 → 2.93** | ✅ NG2. Router mode only (an AiMesh node doesn't run dnsmasq); QEMU-tested |
| **curl 8.17.0, zlib 1.3.2, miniupnpd 2.3.11** | ✅ NG3 |
| **openvpn 2.7.9** (2.4-compatible defaults), **sqlite 3.42.0**, busybox security fixes | ✅ NG4 |
| **Kernel security fixes** (3.10.105–108 stable, SegmentSmack, FragmentSmack, FragAttacks) | ✅ NG5 (kernel stays 3.10.104 for the vendor blobs) |
| **hostapd / wpa_supplicant** CVE-2018-14526, CVE-2019-16275 | ✅ NG6 |
| **lldpd** and **avahi** upstream security fixes (backported onto ASUS's 0.9.8 / 0.7) | ✅ NG7 |
| Device trials | ✅ Every release trial-booted on the author's unit (AiMesh node, wired backhaul). **NG25 permanent since 2027-01-01** (bank B); bank A holds NG24 as the fallback |
| **WireGuard server, DNSFilter, Merlin user hooks, Other Settings page** | ✅ NG8, for router-mode users (off by default) |
| **WireGuard web page** (clients, generated keys, downloadable configs) | ✅ NG9, released in ng10 |
| **Safe update check** (this project's releases, verified TLS) and web UI firmware upgrade disabled | ✅ NG10 |
| **QR codes** for WireGuard client configs | ✅ NG11, released in ng11 |
| **Release link on the Firmware Upgrade page** instead of the dead Upgrade dialog | ✅ NG12, released in ng12 |
| **Security fixes for ASUS's own services**: web UI login bypass (router mode), upload handler, format strings, IFTTT token page, QoS script input, infosvr and wanduck bounds; printer servers off unless enabled | ✅ NG13, released in ng14 |
| **LED off / night schedule** (Tools → Other Settings) | ✅ NG13, released in ng14; checked on the device |
| **NTP server for the LAN**, **custom DHCP options** (router mode) | ✅ NG13, released in ng14 |
| **DNS-over-TLS** (stubby, Merlin-style presets; router mode) | ✅ NG13, released in ng14; real DoT queries tested under QEMU |
| **Fewer open ports on a node** (log server, wanduck, infosvr) | ✅ NG14, released in ng14 |
| **WireGuard client** (provider `.conf` import, per-device routing, kill switch; router mode) | ✅ NG14, released in ng14; routing tested against a real WireGuard peer in a container |
| **SSH brute-force protection**, remote syslog settings | ✅ NG14, released in ng14 |
| **USB/AiCloud packages**: pcre 8.45, libxml2 2.13.9, lighttpd and samba security backports | ✅ NG14, released in ng14 |
| **Settings backup/restore**, **Health page** (48 h history) | ✅ NG15, released in ng17 |
| **DNS ad-blocking** (router mode), **samba 3.6** (USB), WireGuard client IPv6 + port forwards | ✅ NG15, released in ng17 |
| **Signed releases** | 🔧 NG15 code and workflow ready; needs the owner's key ([SIGNING](docs/SIGNING.md)) |
| **SSH and kernel hardening**, **softcenter and AiCloud removed** (−2.7 MB), samba settings page, **per-device traffic** (Tools → Traffic), opt-in **WPA3** (separate build flag) | ✅ NG16, released in ng17 |
| **NG18**: 32 kernel backports, OpenSSL 3.5.10, dbus 1.14, Bluetooth off after setup, uClibc resolver fixes, minidlna 1.3.3 and media libraries, sqlite 3.54.1, dnsmasq master | ✅ Trial 1 h 5 min clean; released in ng20 |
| **NG19**: conntrack helpers as modules, hostapd/wpa_supplicant and busybox tar fixes, smartdns from source with certificate checks | ✅ Released in ng20 |
| **NG20**: 23 kernel backports (TCP/IP, BlueBorne and other L2CAP fixes) | ✅ Release ng20-r5.2.9 (includes NG18, NG19) |
| **NG21**: KNOB and kernel Bluetooth records, remaining kernel network and USB/filesystem records, openvpn 2.7.10 | ✅ Released in ng23 |
| **NG22**: 101 kernel commits (CIFS client, IPv6, USB, filesystems), bridge netfilter off in AP/node modes | ✅ Trial 6 h clean; released in ng23 |
| **NG23**: last open kernel records with a safe 3.10 fix | ✅ Release ng23-r5.2.9 (includes NG21, NG22) |
| **NG24**: dropbear 2026.95, curl 8.24.0, dbus, libid3tag and kernel fixes | ✅ Release ng24-r5.2.9 |
| **NG25**: Health page no longer crashes the Wi-Fi firmware; automatic reboot when the Wi-Fi recovery fails | ✅ Permanent on the author's unit; release ng25-r5.2.9 |
| BlueZ bluetoothd (13 open CVEs) | ⛔ Can't be rebuilt: ASUS's BLE-setup service code (`profiles/aqis/bleencrypt`) is not in the GPL tree, only in the prebuilt binary. Mitigation: Bluetooth off once set up (NG18) |
| Release CI: file-by-file image comparison, SBOM and OSV CVE report ([CI-CHECKS](docs/CI-CHECKS.md)) | ✅ In the release workflow |
| Merlin Wi-Fi survey and VPN status pages | Not planned (need backends this tree doesn't have). Per-device traffic: NG16 (Tools → Traffic); ASUS's Traffic Analyzer (BWDPI) is also in the build |
| Remaining old packages (libgcrypt, iptables, …) | Not used on an AiMesh node |

## Key constraints

- **The kernel stays at 3.10.104.** The WAVE500 Wi-Fi driver, PPA/TMU datapath and GPHY firmware are binary-only blobs built for it.
- **Mainline OpenWrt isn't an option.** GRX350 support was never merged upstream, and there's no open WAVE500 driver.
- **Merlin NG is Broadcom-only**, so we take userspace and packages from it, not the platform.
- **Toolchain:** gcc 4.8.3 (Linaro) with uClibc 0.9.33.2. It ships inside the source tree as 32-bit x86 binaries.

## Build in GitHub Actions

[![Build firmware](https://github.com/mbshin/bluecave-ng/actions/workflows/build.yml/badge.svg)](https://github.com/mbshin/bluecave-ng/actions/workflows/build.yml)

Actions → **Build firmware** → *Run workflow* (or `gh workflow run build.yml -R mbshin/bluecave-ng -f ref=bluecave-ng8`). The `.trx` is uploaded as an artifact (about 40 min). See [docs/BUILD.md](docs/BUILD.md#github-actions). A LAN x86_64 box with Docker is much faster (15 min full, 4–5 min incremental): see [docs/BUILD.md](docs/BUILD.md#fast-local-builds-on-an-x86-box).

## Check an image before flashing

- `scripts/elfcheck.py <rootfs>`: every ELF's libraries present and every imported symbol resolvable. Diff against a known image; it caught a missing `libatomic.so.1` that would have taken down the Wi-Fi.
- `scripts/qemu-smoke/`: run the image's MIPS binaries under QEMU user mode (OpenSSL, TLS, `gencert.sh`, hostapd/wpa_supplicant/openvpn, dropbear, the OpenSSL 1.0 ABI).
- `scripts/trial-boot.sh`: one-shot trial boot on the device (dry run by default; the running bank stays the fallback, either A or B). `scripts/trial-capture.sh` records the trial. See [docs/FLASHING.md](docs/FLASHING.md).
- `scripts/remote-build.sh <ref> [host]`: build an exact commit on a LAN x86 box and run the checks.
- Releases: GitHub Actions → **Release firmware (draft)** ([docs/BUILD.md](docs/BUILD.md#releases)).

## Quick start (local build)

Requirements: Docker. About 15 GB of disk. On Apple Silicon the build runs under x86 emulation, which is slow.

```sh
scripts/build.sh image    # build the Ubuntu 18.04 amd64 build image
scripts/build.sh clone    # clone the firmware fork into a case-sensitive Docker volume
BRANCH=bluecave-ng scripts/build.sh clone build   # build → out/*.trx, log in out/build.log
```

The source must live on a **case-sensitive** filesystem, which is why the build uses a Docker volume. See [docs/BUILD.md](docs/BUILD.md).

## Back up your router first (read-only)

With SSH enabled on the router (LAN only):

```sh
scripts/router-survey.sh admin@<router-ip>                          # hardware/firmware report
SSH_KEY=~/.ssh/id_rsa scripts/router-backup.sh admin@<router-ip>    # dump every MTD partition + SHA256SUMS
```

The backup includes `nvram.txt`, which has your Wi-Fi and admin passwords in plain text. **Keep it private. Never commit it.** `backup/` is gitignored.

## Documentation

| Doc | Contents |
|---|---|
| [docs/HANDOFF.md](docs/HANDOFF.md) | **Start here**: current state, constraints, next actions |
| [docs/RESEARCH.md](docs/RESEARCH.md) | Hardware, ASUS EOL status, existing projects, constraints, sources |
| [docs/PLAN.md](docs/PLAN.md) | Phased plan with progress checkboxes |
| [docs/BUILD.md](docs/BUILD.md) | Build environment, toolchain, git notes, build log |
| [docs/PACKAGES.md](docs/PACKAGES.md) | Package versions SWRT vs Merlin, priorities |
| [docs/OPENSSL-ABI.md](docs/OPENSSL-ABI.md) | OpenSSL 1.0 → 3.5 migration: prebuilt blob analysis and the hybrid design |
| [docs/FLASHING.md](docs/FLASHING.md) | What is safe to flash and when, the A/B bank **one-shot trial boot**, recovery |
| [docs/REVIEW-STEP1.md](docs/REVIEW-STEP1.md) | Independent pre-flash review and the status of its conditions |
| [docs/ROUTER.md](docs/ROUTER.md) | Survey results, NAND layout, SSH access in AiMesh, backup procedure |
| [CHANGELOG.md](CHANGELOG.md) | Release notes: what changed against SWRT 5.2.9 |
| [docs/LOG.md](docs/LOG.md) | Dated work log |

## Credits

- [SWRT-dev/bluecave-asuswrt](https://github.com/SWRT-dev/bluecave-asuswrt) by paldier: the Lantiq platform port this builds on
- [Asuswrt-Merlin](https://github.com/RMerl/asuswrt-merlin.ng) by RMerl: package updates and fixes
- ASUS GPL source releases

## License

Scripts and docs in this repo: **GPL-2.0** (see [LICENSE](LICENSE)), matching the Asuswrt GPL code they build. Firmware source licenses are those of the respective upstream components.
