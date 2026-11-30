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

## Status (2026-11-29)

| Item | State |
|---|---|
| Fork | <https://github.com/mbshin/bluecave-asuswrt>, branches `bluecave-ng` (OpenSSL 1.0 + new SSH) and **`bluecave-ng-ossl35`** (+ OpenSSL 3.5, current) |
| Builds | Green on GitHub Actions (~40 min) and on the LAN box zeus01 (15 min full, 4–5 min incremental) |
| Device | Official **384_46630** on bank B. Our OpenSSL 3.5 image on bank A (trial only) |
| Trial boot 1 | 2026-11-29: booted in 113 s, AiMesh over 2.4 GHz, SSH (dropbear 2026.94), OpenSSL 3.5.9, web server, no crashes. **5 GHz failed** → fixed in `9168c9d4e7`, retest pending |
| Image checks | `scripts/elfcheck.py` (identical to the 1.0 image), `scripts/qemu-smoke/` (all pass) |
| Step 1 review | [REVIEW-STEP1.md](REVIEW-STEP1.md), with a status table of its conditions |
| Router access | SSH LAN-only on **port 2022** (EBG15 setting, synced to the node), key `~/.ssh/bluecave_rsa` |
| Survey and NAND backup | Done: `backup/` (**still to copy off this Mac**) |
| OpenSSL 3.5 | **On** in `bluecave-ng-ossl35`: shim for 1.0 blobs via linker scripts, libatomic, openvpn on 3.5. hostapd/wpa_supplicant 2.6 built from source on 3.5 (no private 1.0.2u needed) |
| Merlin port, other packages | Not started |
| Repos | **Public**: <https://github.com/mbshin/bluecave-ng> (docs/scripts) and the fork. Releases [ng1-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng1-r5.2.9) (2026-12-01), [ng2-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng2-r5.2.9) (2026-12-01), [ng3-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng3-r5.2.9) (2026-12-01) |

## Key facts

- **Device:** Blue Cave at `<bluecave-ip>` (DHCP), MAC `<bluecave-mac>`, fw **3.0.0.4.384_46630** (official, since 2026-11-27; was 384_32948). It's a wireless AiMesh node under an ExpertWiFi EBG15.
- **Hardware:** GRX350 (GRX500 rev 1.2), interAptiv @ 800 MHz, 450 MB RAM, NAND with **dual boot banks A/B** (B active, A = trial image).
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
