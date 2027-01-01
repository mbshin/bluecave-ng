# Plan: Fork SWRT, Enhance from Current Merlin

**Goal:** firmware for the Blue Cave that is maintained, gets security updates, and keeps Wi-Fi and AiMesh working.

**Strategy:** fork **SWRT-dev/bluecave-asuswrt**, which already has the Lantiq platform layer. Then bring in userspace and packages from current **Asuswrt-Merlin NG** (latest tag 3006.102.9). The 3.10 vendor kernel and the WAVE500 blobs stay. See [RESEARCH.md](RESEARCH.md) for why.

```
┌──────────────────────────────────────────────────────────────┐
│ web UI · httpd · rc · services   ← port from Merlin NG        │
│ openssl · dnsmasq · dropbear · curl · openvpn · wireguard     │
│                                   ← bump to current upstream  │
├──────────────────────────────────────────────────────────────┤
│ Lantiq platform: kernel 3.10.104, UGW SDK 7.2.x,             │
│ WAVE500 driver/fw, PPA/TMU, GPHY fw  ← keep (SWRT), backport  │
│                                         kernel CVE fixes only │
├──────────────────────────────────────────────────────────────┤
│ U-Boot (NAND)                        ← don't touch            │
└──────────────────────────────────────────────────────────────┘
```

## Phase 0: Protect the hardware (before any flashing)

- [ ] Solder a UART header and connect a 3.3 V USB-TTL adapter. Confirm the U-Boot console works.
- [x] Dump every MTD partition over SSH with `scripts/router-backup.sh`: `backup/mtd-20261127-050147/` (207 MB, size-verified, SHA256SUMS). See [ROUTER.md](ROUTER.md).
- [ ] Copy the backup off this Mac. It includes `calibration` (irreplaceable) and `nvram.txt` (plain-text passwords).
- [x] Record the stock state with `scripts/router-survey.sh`: `backup/survey-20261127-050134.txt` (fw 384_32948, GRX350, dual-bank A/B).
- [ ] Check recovery: make sure the ASUS rescue mode or U-Boot TFTP recovery can reflash stock 384.46630.
- [~] ~~Move the Blue Cave out of AiMesh or wire it~~: not allowed (user constraint: stays a wireless node). Replaced by the A/B one-shot trial boot, which needs no cable.
- [x] Work out how the updater picks bank A or B: `update_chk` 0–3 in U-Boot; 3 = boot A once, then B. Rehearsed with official images and used for the first custom trial (see [FLASHING.md](FLASHING.md)).

## Phase 1: Build environment and baseline

- [x] Docker build container: Ubuntu 18.04, `linux/amd64`, i386 libs (`docker/Dockerfile`). The i386 toolchain runs under emulation on Apple Silicon. See [BUILD.md](BUILD.md).
- [x] Clone SWRT, run `make bluecave`, and get a `.trx` out of it (CI run `45895088817`; LAN box zeus01 in 15 min).
- [~] Flash and check Wi-Fi on both bands and AiMesh: done with the OpenSSL 3.5 image instead of the plain baseline (trial boot 2026-11-29). 2.4 GHz and AiMesh OK, 5 GHz failed → fixed, retest pending.
- [x] Document the toolchain: gcc 4.8.3 Linaro, uClibc 0.9.33.2, i386 host binaries (see RESEARCH.md §6).

## Phase 2: Fork and repo layout

- [x] Fork `SWRT-dev/bluecave-asuswrt` on GitHub: <https://github.com/mbshin/bluecave-asuswrt> (2026-11-27).
- [x] Remotes: `origin` (your fork), `swrt` (upstream SWRT), `merlin` (`RMerl/asuswrt-merlin.ng`, as a reference for cherry-picks only). Local clone in `src/`.
- [x] Branches: `master` follows SWRT, `bluecave-ng` holds your changes. **Pushed 2026-11-27** (commits d2a52749e, 9923cbafb, 2bae6f2d0).
- [x] Rule: never commit upstream test/demo private keys (GitHub push protection blocks them). Strip `*.pem`/`*.key` that contain private keys when importing packages.
- [x] CI: GitHub Actions workflow `build.yml` in this repo (manual dispatch with repo/ref/target, `.trx` + log artifacts). First run 2026-11-27.

## Phase 3: Security-critical package updates (highest value)

See [PACKAGES.md](PACKAGES.md) for the version gap table (inventory done 2026-11-27).

Progress:
- [x] OpenSSL 3.5.9 + `openssl10-compat`/`openssl11-compat` imported from Merlin and wired into the build (`RTCONFIG_OPENSSL35`, `OPENSSL35=y`). Commits `d2a52749e` + `2bae6f2d0` on `bluecave-ng` (pushed). **Not turned on for BLUECAVE yet.**
- [x] **dropbear 2019.78 → 2026.94** from Merlin, plus a ported `rc/ssh.c` (keys in /jffs/.ssh, ed25519, no DSS, multiple keys, forwarding opt-in, LAN-IP bind kept). Commit `9923cbafb`, link fix `10681c21c6` (ASUS hooks missing from SWRT gated). Builds on CI (run `45966381209`). Not device-tested yet.
- [x] Prebuilt scan finished: **52 blobs on OpenSSL 1.0.0**, 308 imported symbols. The Merlin shim covers 43, 230 forward by name, 35 need implementations. See [OPENSSL-ABI.md](OPENSSL-ABI.md)
- [x] Exact gap: 40 symbols missing from 3.5. Stack-context functions are used **only** by Lantiq hostapd/wpa_supplicant, which confirms the hybrid design.
- [x] Wrote the Blue Cave shim (`DT_NEEDED` on 3.5, 36 removed symbols implemented, `make check` against the 151 required symbols). Commit `9bdc2e04ee` (pushed; was `323c076cdc` before the e-mail rewrite). **Not compiled yet.**
- [x] ~~Private OpenSSL 1.0.2u for Lantiq hostapd/wpa_supplicant~~: not needed. In this tree hostapd/wpa_supplicant 2.6 are built from source and run on 3.5 (QEMU and on the device).
- [x] Turn on `OPENSSL35=y` for BLUECAVE (branch `bluecave-ng-ossl35`) and fix the breakage: Kconfig symbol, shim SSLv3/SSP, linker scripts for blobs, openvpn, libatomic. Builds green (CI and zeus01).
- [x] Static loader check (`scripts/elfcheck.py`) identical to the 1.0 image; QEMU smoke tests pass; **booted on the device** with OpenSSL 3.5 (2026-11-29).
- [x] dnsmasq 2.84 → 2.93 (NG2, 2026-12-01)
- [x] curl 8.17.0, zlib 1.3.2, miniupnpd 2.3.11 (NG3, 2026-12-01)
- [x] openvpn 2.7.9 with 2.4-compatible defaults, sqlite 3.42.0, busybox security patches (NG4, 2026-12-02)
- [x] Kernel security fixes: 3.10.105–108 stable, SegmentSmack, FragmentSmack, FragAttacks (NG5, 2026-12-02)
- [x] hostapd/wpa_supplicant CVE-2018-14526, CVE-2019-16275 (NG6, 2026-12-02)
- [x] lldpd and avahi upstream security fixes, backported (NG7, 2026-12-03; released as ng7-r5.2.9 with NG5 and NG6)
- [x] NG8 (`bluecave-ng8`): WireGuard server, DNSFilter, remaining Merlin 384 user hooks, Tools → Other Settings (2026-12-04; released as ng8-r5.2.9)
- [x] NG9 (`bluecave-ng9`): WireGuard web page with client management (released in ng10)
- [x] NG10 (`bluecave-ng10`): update check against this project's releases, web UI / AiMesh firmware upgrade disabled (2026-12-05; released as ng10-r5.2.9)
- [x] NG11 (`bluecave-ng11`): QR codes on the WireGuard page (permanent 2026-12-05; released as ng11-r5.2.9 2026-12-06)
- [x] NG12 (`bluecave-ng12`): release link on the Firmware Upgrade page (permanent and released as ng12-r5.2.9, 2026-12-06)
- [x] NG13 (released in ng14-r5.2.9) (user: "apply all suggested"): security fixes from the ASUS-service audit (httpd login bypass in router mode, upload nvram allow-list, format string, IFTTT token CGI, QoS field validation, printer servers off by default, infosvr/wanduck bounds); LED off + night schedule; NTP server + custom DHCP options; DNS-over-TLS (stubby, router mode). Merged into `bluecave-ng13` @ `f806bd12d` (one conflict in rc/ntp.c, both sides kept); full build OK (sha256 `ea9a45c7…`, +168 KB), elfcheck identical, 8/8 QEMU incl. real DoT through stubby, busybox ntpd serves time under QEMU; trial 16 since 2026-12-06 05:19 (device checks passed)
- [x] NG14 (released in ng14-r5.2.9) (user: "apply all suggested"; release together with NG13): fewer node ports, WireGuard client, SSH brute-force protection, remote syslog settings, pcre 8.45, libxml2 2.13.9, lighttpd and samba backports, WireGuard server NAT fix. Four agents (`ng14-ports`, `ng14-wgc`, `ng14-usb`, `ng14-extras`) merged into `bluecave-ng14` @ `bab09de62`; full build OK (sha256 `2ecf566c…`), elfcheck identical, 8/8 QEMU, lighttpd traversal refused (403) with the image's binary; next a trial. Open: samba 3.6 switch
- [x] NG16 (released in ng17-r5.2.9) (user: "go all"): SSH and sysctl hardening, softcenter + AiCloud removed, samba page, per-device traffic, opt-in WPA3; on trial since 2026-12-06 08:51 (avahi regression found → fixed in NG17)
- [x] NG17 (released in ng17-r5.2.9): expat/curl/busybox/libevent/lldpd/samba fixes, own DNS via dnsmasq, media server off, no Time Machine, avahi watchdog, stripped libs; full build OK (33.4 MB, −1.46 MB vs NG16), 8/8 QEMU; trial on the user's choice
- [x] NG15 (released in ng17-r5.2.9) (user: "All six"): backup/restore, Health page, DNS ad-blocking, samba 3.6.25, WireGuard client IPv6 + port forwards, signed releases. Six agents (`ng15-*`) merged into `bluecave-ng15` @ `4158fb8b0` (additive conflicts in rc Makefile/services.c/rc.h, both sides kept); full build OK (sha256 `b1eac9ad…`, 352 KB smaller than NG14), elfcheck identical, 8/8 QEMU; image's smbd 3.6.25 served a file over SMB1 under QEMU. Signing needs the owner's key
- [x] NG18, NG19, NG20: kernel backports, OpenSSL 3.5.10, conntrack helpers as modules, TCP/IP and BlueBorne fixes (released in ng20-r5.2.9, 2026-12-06)
- [x] NG21, NG22, NG23: KNOB, about 200 kernel commits, openvpn 2.7.10, bridge netfilter off on nodes (released in ng23-r5.2.9, 2026-12-11)
- [x] NG24: dropbear 2026.95, curl 8.24.0, dbus/libid3tag and 4 kernel backports (released as ng24-r5.2.9, 2026-12-11)
- [x] Release workflow runs the QEMU smoke tests (2026-12-04)
- [ ] Not planned: Merlin Wi-Fi survey, VPN status pages (per-device traffic: NG16)

Order is by exposure on the WAN and LAN.

| Package | Why | Notes |
|---|---|---|
| openssl | TLS for web UI, VPN, DDNS | Try 3.x; fall back to 1.1.1 plus backports if the toolchain can't build it |
| dnsmasq | DNS/DHCP, history of CVEs | Merlin keeps this current. Take its version |
| dropbear | SSH | Simple bump |
| curl / libcurl | DDNS, firmware checks | |
| busybox | Shell and utilities | |
| openvpn | VPN server/client | |
| miniupnpd | UPnP, exposed on the LAN | |
| wireguard | ✅ NG8 | `wireguard-linux-compat` module plus `wireguard-tools`, server via nvram/SSH. A web page is still to do |

For each package: diff the SWRT version against the Merlin version, take Merlin's version and patches, build, then run a smoke test on the device.

## Phase 4: Port Merlin userspace (largest piece)

- [ ] Diff `release/src/router/{rc,httpd,shared,www}` between SWRT and Merlin **`384.14_x`** (same ASUS 384 base), then selectively against `main`.
- [ ] Cherry-pick by feature, not by bulk merge. Merlin's code is full of Broadcom `#ifdef`s, and ASUS 386+ dropped Lantiq paths.
- [ ] Order: security fixes in httpd/auth, then the Merlin addon API (`/jffs/scripts`, amtm), then DoT/DNS features, then UI.
- [ ] Wi-Fi settings code must keep calling the Lantiq/WAVE APIs (`wlcsm`/`wave` utilities), not the Broadcom `wl`.

## Phase 5: Kernel hardening (limited)

- [ ] Backport selected 3.10 CVE fixes in netfilter, TCP and PPP. The CIP/SLTS and Debian/Ubuntu 3.x trees are possible sources **(unverified)**.
- [ ] Don't change the ABI the binary modules depend on, or the WAVE and PPA modules will stop loading.

## Phase 6: Release

- [ ] Versioning: `BLUECAVE_NG_<swrt-ver>_<n>`.
- [ ] Release notes that list package versions and CVEs fixed.
- [ ] Optionally send generic fixes back to SWRT upstream.

## Risks

| Risk | Mitigation |
|---|---|
| Bricked unit | UART plus full NAND backup before Phase 1 flashing. Never flash U-Boot |
| Toolchain too old for modern packages | Find out in Phase 1. Fallback is the newest version that builds, plus backported patches |
| Mismatch with SWRT's Wi-Fi blobs | Keep `proprietary/` untouched. Test Wi-Fi after every change |
| AiMesh incompatible with newer ASUS nodes | Test against your other nodes. AiMesh protocol code is closed source in ASUS GPL |
| One-person upstream (SWRT) disappears | Your fork stands alone after Phase 2 |

## Next actions (2026-12-31)

Phases 0–3 and 6 are done (releases ng1 to ng24-r5.2.9). The user had stopped the NG series after NG24; NG25 was started on 2026-12-31 to fix the crash below (see [HANDOFF](HANDOFF.md) and [LOG](LOG.md)).

1. **NG25** (permanent on the device since 2027-01-01; release approved, build running): fix the Wi-Fi firmware crash triggered by the Health sampler's temperature reads (NG15, released since ng17; stalled the node on 2026-12-26), guard the same call in the System Information page, and reboot the node when the Wi-Fi recovery fails ([HANDOFF](HANDOFF.md)).
2. Owner: create the release signing key ([SIGNING](SIGNING.md)); WPA3 test build with a WPA3 device; decide whether to remove Bluetooth entirely.
3. Copy `backup/` off this Mac.
4. Turn off SSH on the main router when the firmware work is done.

Earlier next actions (2026-11-29) are done: 5 GHz fix and second trial, soak and bank commit, Phase 3 packages, first public release.
