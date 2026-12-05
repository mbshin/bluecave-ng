# Blue Cave NG: Docs

Custom, maintained firmware for the end-of-life **ASUS Blue Cave** (Intel GRX350 + WAVE500). It's based on a fork of SWRT and brings in code from Asuswrt-Merlin (`384.14_x` for rc/httpd/web UI, `main` for packages).

| Doc | Contents |
|---|---|
| [HANDOFF.md](HANDOFF.md) | **Start here**: snapshot of state, constraints, next actions |
| [RESEARCH.md](RESEARCH.md) | Hardware, ASUS EOL status, existing projects, constraints, sources |
| [PLAN.md](PLAN.md) | Phased plan with progress checkboxes and next actions |
| [BUILD.md](BUILD.md) | Docker build environment, toolchain, build log, incidents |
| [PACKAGES.md](PACKAGES.md) | Package versions SWRT vs Merlin NG, porting priorities |
| [ROUTER.md](ROUTER.md) | Mesh topology, the Blue Cave node, SSH access, survey results, NAND layout, backup |
| [OPENSSL-ABI.md](OPENSSL-ABI.md) | 52 prebuilt blobs on OpenSSL 1.0: symbol coverage, risks, design and outcome |
| [FLASHING.md](FLASHING.md) | A/B banks, `update_chk`, the manual one-shot trial boot |
| [REVIEW-STEP1.md](REVIEW-STEP1.md) | Independent pre-flash review and condition status |
| [LOG.md](LOG.md) | Dated log of everything done, external changes and how to undo them |

## Status (2026-12-03)

| Item | State |
|---|---|
| Fork | <https://github.com/mbshin/bluecave-asuswrt>, one branch per version: `bluecave-ng-ossl35` (NG1) → `bluecave-ng2` … `bluecave-ng7` → `bluecave-ng8` → `bluecave-ng9` (WireGuard page) → **`bluecave-ng10`** (safe update check; released, on the device) → **`bluecave-ng11`** (WireGuard QR codes, released, on the device) → `bluecave-ng12` (release link on the Firmware Upgrade page, released, on the device) → `bluecave-ng13` (security fixes, LED schedule, NTP server, DHCP options, DNS-over-TLS; on trial) → `bluecave-ng14` (node ports, WireGuard client, SSH protection, USB packages; on trial) → `bluecave-ng15` (backup, health, ad-blocking, samba 3.6, WireGuard IPv6, signing; building) |
| Builds | Green on GitHub Actions (~40 min) and on the LAN box zeus01 (~15 min full, 4–5 min incremental) |
| Device | **NG10** permanent on bank A since 2026-12-05; **NG8** on bank B (fallback) |
| Releases | Public: ng1–ng4, [ng7-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng7-r5.2.9) (includes NG5 (kernel) and NG6 (hostapd/wpa_supplicant)) [ng8-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng8-r5.2.9) and [ng10-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng10-r5.2.9), which includes NG9, [ng11-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng11-r5.2.9), **[ng12-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng12-r5.2.9) (Latest)** |
| Image checks | `scripts/elfcheck.py` (loader check vs a known image), `scripts/qemu-smoke/` (openvpn, dnsmasq, curl, miniupnpd, lldpd, avahi, wireguard-tools; all pass on NG9; also run by the release workflow) |
| Step 1 review | [REVIEW-STEP1.md](REVIEW-STEP1.md), with a status table of its conditions |
| Router access | SSH LAN-only on **port 2022** (EBG15 setting, synced to the node), key `~/.ssh/bluecave_rsa` |
| Survey and NAND backup | Done: `backup/` (**still to copy off this Mac**) |
| OpenSSL 3.5 | Since NG1: shim for 1.0 blobs via linker scripts, libatomic. hostapd/wpa_supplicant 2.6 built from source on 3.5 |
| Packages | See [PACKAGES.md](PACKAGES.md): everything a node runs that faces the network is updated or patched |
| WireGuard server, DNSFilter, Merlin hooks, Other Settings | ✅ NG8; WireGuard web page NG9 (released in ng10) |
| Firmware update check | ✅ NG10: this project's GitHub releases instead of the SWRT server; web UI / AiMesh upgrade disabled |

## Key facts

- **Device:** Blue Cave at `<bluecave-ip>` (DHCP), MAC `<bluecave-mac>`, runs **NG10** (`BLUECAVE_NG10_R5.2.9`, since 2026-12-05; NG8 from 2026-12-04; NG7 from 2026-12-03; was official 384_46630, before that 384_32948). It's a wireless AiMesh node under an ExpertWiFi EBG15.
- **Hardware:** GRX350 (GRX500 rev 1.2), interAptiv @ 800 MHz, 450 MB RAM, NAND with **dual boot banks A/B** (A = NG12 permanent, B = NG14 on trial).
- **Kernel:** stays at **3.10.104**, because the vendor Wi-Fi and datapath blobs require it. The stock kernel was built with the same gcc 4.8.3 as our toolchain.
- **Toolchain:** gcc 4.8.3 Linaro with uClibc 0.9.33.2. Host binaries are i386 and run under emulation on Apple Silicon.
- **Merlin:** the `main` reference is 3006.102.9, which is Broadcom-only, so we take packages from it. The 384 branches share the Blue Cave's base.
- **Build location:** a case-sensitive filesystem only (Docker volume, CI, or zeus01), never the macOS `src/` clone (45 case collisions).

## Repo layout

```
bluecave/
├── docs/            these docs
├── docker/          build image
├── scripts/         build.sh, router-survey.sh, router-backup.sh, elfcheck.py, qemu-smoke/
├── src/             fork clone (read and edit only, gitignored)
├── out/             build logs, .trx, scan results (gitignored)
└── backup/          router survey + NAND dumps (gitignored, SENSITIVE)
```
