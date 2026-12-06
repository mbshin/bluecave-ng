# Flashing a Build to the Blue Cave

> Status 2026-12-06: the author's Blue Cave runs **NG20 from bank A** (permanent since 2026-12-06 18:55, `update_chk=0`, after 1 h 50 min clean on its trial) and the **NG21 trial in bank B** since 2026-12-07 04:15 (booted once; any reboot returns to NG20). NG17 is no longer on the device. Both were installed with the one-shot trial boot below and committed by hand after a good trial.

## Single-device reality

There's **one Blue Cave and no spare**, so every flash goes to the real unit. That's acceptable because of its role:

- It's a **leaf AiMesh node** serving ~1 client. The main router and the other nodes carry the network. If the Blue Cave goes down, **the network stays up**, so the Blue Cave is its own test device.
- "Test network" just means **a cable**. Connect a Blue Cave LAN port to a spare LAN port on the main router (or any wired node) and flash over the cable. Don't flash while relying on its wireless backhaul.
- The real risk is the **device**, not the network. The protection is the NAND backup (done; copy it off the Mac), Rescue Mode and stock `.trx` restore, and, for anything beyond step 3, a **UART console** (3.3 V USB-TTL adapter, about $5).
- Move its client (the smart speaker) to another node first, so nothing depends on it during testing.

## Constraint: no configuration changes (2026-11-27)

The user can't rewire or change the network. (2026-11-29: the Blue Cave turned out to be **already wired** to the EBG15's `eth1` port; the official firmware uses the cable as backhaul. The text below was written assuming wireless only.) Consequences:

- **Step 0 (official ASUS image)** goes through **AiMesh firmware update from the main router**, over the existing wireless backhaul. This is the standard ASUS path; settings are kept and the node rejoins automatically.
- **Custom images (steps 1–4)** can't be pushed by AiMesh. They must be uploaded to the node directly (SSH or the node's own UI) over Wi-Fi, and after reboot the node must **rejoin the mesh wirelessly on its own**. If it doesn't, the only recovery is **physical**: reset button or Rescue Mode at the device.
- **Physical access:** confirmed (2026-11-27). The user can reach the power and reset button for Rescue Mode recovery.

## What's safe to flash, and when

| Image | Contents | Flash? |
|---|---|---|
| **ASUS official `3.0.0.4.384.46630`** | Final ASUS release (2021). The unit runs 384_32948 (2018) | ✅ **Step 0, done 2026-11-27** (AiMesh upload, about 3.5 minutes from upload to back online). Nearly risk-free, real fixes, and a rehearsal of the cable, upload and AiMesh re-join procedure on the only unit. Also use it to rehearse **Rescue Mode** |
| SWRT R5.2.9 prebuilt (SourceForge) | Upstream SWRT, built by its maintainer | ✅ **Step 1.** It proves the custom-firmware flash and AiMesh path with an image others already use |
| CI `master` build (`bluecave-<sha>.trx`) | Our build of the unmodified SWRT 5.2.9 | ✅ After the step above. It validates **our** toolchain and build |
| CI `bluecave-ng` build, OpenSSL 1.0 default | SWRT + dropbear 2026.94 + new `rc/ssh.c` | ⚠️ After `master` works. Risk: SSH start-up. Boot, Wi-Fi and AiMesh are unchanged |
| `bluecave-ng-ossl35` (`OPENSSL35=y`) | + OpenSSL 3.5, 1.0 shim, libatomic; hostapd/wpa_supplicant built against 3.5 | ✅ Released as [ng1-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng1-r5.2.9) (`6616bb1db3`). Trial 4 on the author's unit: 35 h as an AiMesh node (wired backhaul), Wi-Fi clients on both bands; since 2026-12-01 its permanent firmware (`update_chk=0`). Untested: router mode, VPN server, web UI upgrade. Trial-boot it first; to keep it after a good trial, set `update_chk=0` on the running node (back to the other bank: `update_chk=2`; reboot) |
| `bluecave-ng2` | NG1 + dnsmasq 2.93 | ✅ Released [ng2-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng2-r5.2.9). dnsmasq only runs in router mode; tested in QEMU (`scripts/qemu-smoke/dnsmasq-router.sh`) |
| `bluecave-ng3` | NG2 + curl 8.17.0, zlib 1.3.2, miniupnpd 2.3.11 | ✅ Released [ng3-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng3-r5.2.9); curl HTTPS checked on the device. miniupnpd router mode only, QEMU-tested |
| `bluecave-ng4` | NG3 + openvpn 2.7.9 (2.4-compatible defaults), sqlite 3.42.0, busybox security fixes | ✅ Released [ng4-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng4-r5.2.9); ran permanently on the author's unit |
| `bluecave-ng5`, `bluecave-ng6` | NG4 + kernel security fixes; + hostapd/wpa_supplicant fixes | ✅ Trial-booted (NG5 ~3 h, NG6 ~6 h, clean); Released only as part of ng7 |
| **`bluecave-ng7`** | NG6 + lldpd and avahi security fixes | ✅ Released [ng7-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng7-r5.2.9); permanent on the author's unit 2026-12-03, now its fallback (bank A); lldpd neighbors, mDNS and both backhauls checked on the device |
| **`bluecave-ng8`** | NG7 + WireGuard server, DNSFilter, Merlin user hooks, Other Settings page (all off by default) | ✅ Released [ng8-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng8-r5.2.9); 6 h trial clean, permanent 2026-12-04, now the fallback (bank B); `wireguard.ko` load and `wg0` create/configure checked on the device. Not tested: handshake with a peer, router mode, DNSFilter |
| `bluecave-ng9` | NG8 + WireGuard web page (VPN → WireGuard: clients, generated keys, downloadable configs) | 🔧 Built, QEMU-tested; 6 h trial clean 2026-12-04 (5 GHz backhaul stayed down, cable and 2.4 GHz up). Released only as part of ng10 |
| **`bluecave-ng10`** | NG9 + update check against this project's releases (verified TLS, nothing sent); web UI / AiMesh firmware upgrade disabled | ✅ **Released [ng10-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng10-r5.2.9) (Latest)**; permanent on the author's unit since 2026-12-05 (bank A); update check and upgrade refusal checked on the device |
| `bluecave-ng11` | NG10 + QR codes for WireGuard client configs | ✅ Released as ng11-r5.2.9; permanent on the author's unit since 2026-12-05 |
| `bluecave-ng12` | NG11 + release link on the Firmware Upgrade page | ✅ Released as ng12-r5.2.9; permanent on the author's unit since 2026-12-06 |
| `bluecave-ng13` | NG12 + security fixes for ASUS services, LED schedule, NTP server, custom DHCP options, DNS-over-TLS | 🔧 Built 2026-12-06, 8/8 QEMU tests; trial 16 ~1 h clean; released with NG14 |
| `bluecave-ng14` | NG13 + fewer node ports, WireGuard client, SSH brute-force protection, syslog settings, pcre/libxml2 updates, lighttpd/samba backports | 🔧 Built 2026-12-06, 8/8 QEMU tests; on trial since 2026-12-06 (bank B); NG13 + NG14 to be released together |
| `bluecave-ng15` | NG14 + backup/restore, health page, ad-blocking, samba 3.6, WireGuard client IPv6/port forwards, signed-release check | 🔧 Built 2026-12-06, 8/8 QEMU tests; trial on the user's choice |

## Before any flash

- [x] Full NAND backup, including **`calibration`** (mtd4), with SHA256SUMS. Copy it **off the Mac**.
- [ ] **Wired connection** to a spare LAN port on the main router or a wired node. The Blue Cave is a *wireless* AiMesh node, and flashing or resetting drops the backhaul.
- [ ] Move its client(s) to another node.
- [ ] Remove the node from AiMesh in the main router UI (or accept that you'll re-add it afterwards).
- [ ] Optional but strongly recommended: **UART console** (3.3 V, `ttyLTQ0` 115200 8N1) so a failed boot can be recovered.
- [ ] Know the recovery path. ASUS **Rescue Mode**: power off, hold Reset, power on and keep holding until the LED blinks slowly. Then use the ASUS Firmware Restoration utility or TFTP to `192.168.1.1` with stock `3.0.0.4.384.46630`. Test this **with the stock image first**, if possible.

## Verify the download

Releases are signed (see [SIGNING.md](SIGNING.md)): download the `.trx`, `SHA256SUMS` and `SHA256SUMS.sig` of the same release into one directory and check them before anything else:

```sh
scripts/verify-release.sh path/to/3.0.0.4_….trx          # or the openssl/sha256sum commands in SIGNING.md
scripts/trial-boot.sh --verify-only path/to/3.0.0.4_….trx # same, plus CRC/layout checks; no router needed
```

Releases up to ng14 predate signing and only have `SHA256SUMS`. For them, and for your own builds, use `--unsigned` with `trial-boot.sh`.

## How to flash

1. Download the artifact: Actions → run → **bluecave-&lt;sha&gt;** → unzip → `*.trx`.
2. Connect a PC to a Blue Cave LAN port. Factory-reset the node, or open its own web UI.
3. Administration → **Firmware Upgrade** → *Manual firmware update* → upload the `.trx`.
4. Wait 5 minutes without powering off.
5. Check: web UI loads, both bands broadcast, SSH (LAN only), `uname -a`, `nvram get buildinfo`, and AiMesh re-join from the main router.

## A/B banks

The NAND has kernelA/rootfsA and kernelB/rootfsB on UBI. The updater writes the **inactive** bank and switches permanently; there's no automatic fallback, but U-Boot's `update_chk` gives a one-shot trial. Details below.

## Upgrade path and bank fallback (read from source and device, 2026-11-27)

**Upgrade chain** (stock firmware and SWRT alike): `cfg_client` or httpd writes `/tmp/linux.trx` → rc service `restart_upgrade` → `update_trx()` (`shared/sysdeps/lantiq/private.c`) cuts out the `XRX500 Fullimage` → `/usr/sbin/upgrade /tmp/fullimage.img fullimage 0 1` (Lantiq, closed source) → `vol_mgmt upgrade_dualvol_stdin` writes kernel/rootfs of the **inactive** bank, then sets `active_bank` and `update_chk` (0 = A, 2 = B). Then rc reboots.
- `update_trx()` does **not** check the CRC. Check it before uploading (our pre-flight does).

**U-Boot bank selection** (env in `ubootconfigA/B`, redundant copies): `ubi_init` runs `check_image$(update_chk)`:

| `update_chk` | Boots | Then |
|---|---|---|
| 0 | A | stays A |
| 1 | B | saves `update_chk=0` → **next boot A** (one-shot trial of B) |
| 2 | B | stays B |
| 3 | A | saves `update_chk=2` → **next boot B** (one-shot trial of A) |

- There is **no automatic fallback** (no bootcount). The normal upgrade sets 0 or 2, which is a permanent switch.
- Nothing in userspace touches `update_chk` except `vol_mgmt` during an upgrade. So a trial stays a trial until it's committed by hand (`uboot_env --set --name update_chk --value 0|2`).
- **Trial-boot recipe for custom images:** run `upgrade` by hand (no reboot), then set `update_chk` to the trial value for the new bank (3 if the new bank is A, 1 if it's B), verify it, and reboot. If the new image hangs or loses the backhaul, **one power cycle boots the previous official bank**. If it works, commit over SSH.
- **Rehearsed 2026-11-27/28 with two official images:** `update_chk=3` → booted A once (U-Boot saved 2) → power cycle → back on B.
- **Used for real 2026-11-29** with our OpenSSL 3.5 image on bank A: booted it once, a plain `reboot` returned to official on B. State now: bank B = official 384_46630 (active, `update_chk=2`), bank A = our trial image (`9cf827a`).
- Caveats from the rehearsal: the node's IP is **DHCP and changed** across the trial boot (find it by ARP sweep for its MAC). The image you trial must ship `uboot_env` to commit itself (384_32948 doesn't); otherwise commit is done from the other bank. `wlc*_state` isn't a reliable backhaul check on its own.

## Scripted trial boot: `scripts/trial-boot.sh`

```sh
scripts/trial-boot.sh <admin-user>@<bluecave-ip> image.trx          # dry run: node + image checks only
scripts/trial-boot.sh <admin-user>@<bluecave-ip> image.trx --yes    # upload, verify, write the other bank, arm, reboot
scripts/trial-boot.sh <admin-user>@<bluecave-ip> --rearm --yes      # the other bank already holds the image: arm + reboot
scripts/trial-boot.sh --verify-only image.trx                         # signature + image checks only, no router
```

Before contacting the node it verifies the release signature with `scripts/verify-release.sh`. `SHA256SUMS` and `SHA256SUMS.sig` must sit next to the `.trx`. If verification fails, it aborts. Pass `--unsigned` for your own builds or for pre-signing releases.

The running bank is the fallback. Running B with `update_chk=2`: it writes A and arms `update_chk=3`. Running A with `update_chk=0`: it writes B and arms `update_chk=1`. Any other state: it refuses. It checks the `.trx` CRC, layout and fit (against the target bank's volumes + free LEBs), verifies size + SHA-256 on the node, and after `upgrade` immediately sets and reads back the one-shot value. If arming fails it restores the running bank's value and doesn't reboot. To keep a good trial, set `update_chk` to the new bank's permanent value (0 = A, 2 = B) on the running node. Run `scripts/trial-capture.sh` alongside it. The steps it automates are below.

## Manual trial boot (procedure used 2026-11-29)

Don't use the web UI or AiMesh upload for custom images: they reboot straight into the new bank permanently (`update_chk` 0/2). Do it by hand over SSH from the official firmware (bank B active):

1. Check the image: `scripts/elfcheck.py` diff against a known image, QEMU smoke tests, CRC of the `.trx`.
2. Cut the fullimage: bytes `offsets[0]..offsets[1]` of the `.trx` (little-endian header at 16–28). It must start with uImage magic `27051956`, be `XRX500 Fullimage` → `LTQCPE RootFS` (kernel inside). Check the sizes fit: rootfs LEBs (`ceil(squashfs bytes_used / 126976)`) ≤ the rootfsA volume + UBI free LEBs, kernel ≤ 23 LEBs.
3. Upload: `cat fullimage.img | ssh … 'cat > /tmp/fullimage.img'`. Check the size, `md5sum` and `openssl dgst -sha256` on the node against the local values.
4. Write the inactive bank: `echo 1 > /proc/sys/vm/drop_caches; /usr/sbin/upgrade /tmp/fullimage.img fullimage 0 1` (**no fifth `reboot` argument**, so it doesn't reboot). It sets `update_chk=0` (= boot A permanently) and `active_bank=A`.
5. **Immediately** set the trial flag: `uboot_env --set --name update_chk --value 3`, and read it back.
6. `reboot`. Watch for the node (same IP so far; else ARP sweep for its MAC). Our firmware's dropbear doesn't need the `+ssh-rsa` options; the official one does.
7. Check: `nvram get extendno` (ours: `BLUECAVE_R5.2.9-g…`; official: `46630-g3e43ad7`), `/proc/cmdline` (`rootfsname`), `update_chk=2`, `iw dev wlanN link`/`info` for both backhauls and both APs, `hostapd_cli status`, clients, `/tmp/syslog.log` errors.
8. End the trial with `reboot` (or a power cycle): back to official on B. To keep the new image instead (only after a soak), `uboot_env --set --name update_chk --value 0`.

Trial 1 timings: node down 05:27:48, back with SSH 05:29:40 (113 s).
