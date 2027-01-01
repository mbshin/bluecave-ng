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

## Status (2027-01-01)

| Item | State |
|---|---|
| Fork | <https://github.com/mbshin/bluecave-asuswrt>, one branch per version: `bluecave-ng-ossl35` (NG1) → `bluecave-ng2` … `bluecave-ng17` (released as ng17-r5.2.9) → `bluecave-ng18` → `bluecave-ng19` → `bluecave-ng20` (released as ng20-r5.2.9) → `bluecave-ng21` → `bluecave-ng22` → `bluecave-ng23` (released as ng23-r5.2.9) → `bluecave-ng24` (released as ng24-r5.2.9) → **`bluecave-ng25`** (released as ng25-r5.2.9, permanent on the device) |
| Builds | Green on GitHub Actions (~40 min) and on the LAN box zeus01 (~15 min full, 4–5 min incremental) |
| Device | **NG25** permanent on bank B since 2027-01-01; **NG24** on bank A as the fallback. NG24 stalled on 2026-12-26 and was unstable until a reboot on 12-31, see [HANDOFF](HANDOFF.md) |
| Releases | Public: ng1–ng4, ng7, ng8, ng10, ng11, ng12, ng14, ng17, ng20, [ng23-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng23-r5.2.9) (includes NG21, NG22), [ng24-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng24-r5.2.9), **[ng25-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng25-r5.2.9) (Latest)** |
| Image checks | `scripts/elfcheck.py` (loader check vs a known image), `scripts/qemu-smoke/` (openvpn, dnsmasq, curl, miniupnpd, lldpd, avahi, wireguard-tools; 8 tests, all pass on NG24; also run by the release workflow); CVE report with kernel records sorted by built files ([CI-CHECKS](CI-CHECKS.md)) |
| Step 1 review | [REVIEW-STEP1.md](REVIEW-STEP1.md), with a status table of its conditions |
| Router access | SSH LAN-only on **port 2022** (EBG15 setting, synced to the node), key `~/.ssh/bluecave_rsa` |
| Survey and NAND backup | Done: `backup/` (**still to copy off this Mac**) |
| OpenSSL 3.5 | Since NG1: shim for 1.0 blobs via linker scripts, libatomic. hostapd/wpa_supplicant 2.6 built from source on 3.5 |
| Packages | See [PACKAGES.md](PACKAGES.md): everything a node runs that faces the network is updated or patched |
| WireGuard server, DNSFilter, Merlin hooks, Other Settings | ✅ NG8; WireGuard web page NG9 (released in ng10) |
| Firmware update check | ✅ NG10: this project's GitHub releases instead of the SWRT server; web UI / AiMesh upgrade disabled |

## Key facts

- **Device:** Blue Cave at `<bluecave-ip>` (DHCP), MAC `<bluecave-mac>`, runs **NG25** (`BLUECAVE_NG25_R5.2.9`, permanent since 2027-01-01); earlier NG24, NG23 and NG22 (12-11), NG21 (12-07), NG20 (12-06), NG17 (12-06), NG10 (12-05), NG8 (12-04), NG7 (12-03), official 384_46630 before that. It's an AiMesh node (wired backhaul) under an ExpertWiFi EBG15.
- **Hardware:** GRX350 (GRX500 rev 1.2), interAptiv @ 800 MHz, 450 MB RAM, NAND with **dual boot banks A/B** (B = NG25 permanent, A = NG24 fallback).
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
