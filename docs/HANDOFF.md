# Handoff — 2026-12-01

Snapshot for whoever picks this up next (human or agent). Read this first, then [PLAN.md](PLAN.md) and [LOG.md](LOG.md).

## TL;DR

- **Device:** one ASUS Blue Cave, a leaf AiMesh node under an ExpertWiFi EBG15, **wired to EBG15 `eth1`** (its uplink port). Backhaul priority on the EBG15: **Ethernet first**.
- **Running NG3 permanently** since 2026-12-01: bank A = `BLUECAVE_NG3_R5.2.9-g5122e5a` (`update_chk=0`); **bank B = NG2** `BLUECAVE_NG2_R5.2.9-g23f4f72` (fallback: `uboot_env --set --name update_chk --value 2; reboot`). NG1 and the official firmware are no longer on the device (NG1 is in the GitHub releases; official from ASUS's `.trx`; full NAND backup in `backup/`).
- **Firmware source:** `mbshin/bluecave-asuswrt`. `bluecave-ng-ossl35` (`6616bb1db3`) = NG1: SWRT 5.2.9 + dropbear 2026.94 + OpenSSL 3.5.9 with a 1.0 shim + libatomic + 5 GHz RE fix. **`bluecave-ng2`** (`23f4f72622`) = NG1 + dnsmasq 2.93 + NG2 label.
- **Releases:** [`ng1-r5.2.9`](https://github.com/mbshin/bluecave-ng/releases/tag/ng1-r5.2.9) public (2026-12-01). [`ng2-r5.2.9`](https://github.com/mbshin/bluecave-ng/releases/tag/ng2-r5.2.9) public (2026-12-01, Latest). **NG3** (`bluecave-ng3` @ `5122e5a685`: curl 8.17.0, zlib 1.3.2, miniupnpd 2.3.11) running on the device; [`ng3-r5.2.9`](https://github.com/mbshin/bluecave-ng/releases/tag/ng3-r5.2.9) public. **NG4** running on the device; [`ng4-r5.2.9`](https://github.com/mbshin/bluecave-ng/releases/tag/ng4-r5.2.9) published 2026-12-02 (Latest). **NG6** (NG5 kernel fixes + hostapd/wpa_supplicant fixes) permanent in bank B since 2026-12-03 04:05. **NG7** (+ lldpd/avahi fixes, `bluecave-ng7` @ `1c8077d837`) permanent in bank A since 2026-12-03 04:14 (6 h capture running); [`ng7-r5.2.9`](https://github.com/mbshin/bluecave-ng/releases/tag/ng7-r5.2.9) published 2026-12-03 (Latest) after a short soak; 6 h capture running. NG5 and NG6 won't be released separately: one release, ng7-r5.2.9, after NG7's trial.
- **Builds:** zeus01 via `scripts/remote-build.sh <branch|sha>` (incremental ~4–5 min; `--full` ~17 min for anything flashed or released; elfcheck diff); GitHub **Release firmware (draft)** (~40 min, needs a branch or full SHA). QEMU tests in `scripts/qemu-smoke/`.
- **Trials:** `scripts/trial-boot.sh` (either bank, dry run first) + `scripts/trial-capture.sh` (6 h capture under `backup/`).

## Now (2026-12-01)

- NG3 6 h capture done (`backup/trial6-20261201/`): clean. Backhaul standby difference: explained (boot-timing race in ASUS's prebuilt AiMesh daemons; see LOG 2026-12-01 05:46), closed.
- **NG4** built on `bluecave-ng4` @ `2357dbb80f` (sqlite 3.42.0, busybox security fixes, openvpn 2.7.9 with 2.4-compatible defaults, libcap-ng). **Running on the device, permanent** (bank B; NG3 in bank A is the fallback). 6 h capture → `backup/trial7-20261202/`; release draft `ng4-r5.2.9` building, publish waits for the user.
- After NG4: WireGuard, Merlin web UI/rc parts, kernel CVE backports ([PACKAGES.md](PACKAGES.md)). dnsmasq and miniupnpd only run in router mode; the author's node can only prove they build and load.
- History scrub of the old LAN IP: declined by the user.

## Trial 2 findings (2026-11-29)

- 5 GHz fixed: AP up, backhaul associated. Ran ≥ 6 h 34 min (05:55 → 12:29) with no reboot.
- 12:29 the node lost power (the user thinks it was unplugged at home), back at 13:44, booted official (fallback worked). Not a firmware fault. No node logs survived (syslog rotation).
- **Our firmware brought up the wireless backhaul with the cable connected** (`wlc=2/2`); official stays on the cable (`wlc=3/3`). The cable belongs in the node's **`eth1`** (uplink) port; at 13:44 it was put back into a LAN port by mistake, fixed by 15:48. Confirm in trial 3 with `scripts/trial-capture.sh` (records port state); if real, look at the prebuilt `amas_*` objects in `rc/prebuild/`.
- Clients: official had 13 (2.4 GHz) + 2 (5 GHz) at 1:45 uptime; ours had 0/0 at 8 min. Compare at the same uptime next time.
- Web UI *AiMesh router detect* is normal (the official firmware shows it too).
- Next trial: run `scripts/trial-capture.sh <admin-user>@<bluecave-ip> backup/trial3-<date>` from the moment the node is back; baseline is in `backup/baseline-official-20261129-1545/`.

## State of each workstream

| Workstream | State | Next action |
|---|---|---|
| Device | NG2 on bank B (permanent), NG1 on bank A (fallback) | Watch the backhaul standby state |
| 5 GHz on RE node | ✅ Fix `9168c9d4e7`, verified on the device (trials 2–5) | none |
| OpenSSL 3.5 | ✅ On in `bluecave-ng-ossl35`, booted on the device | Watch VPN / Let's Encrypt / DDNS / DPI paths (blob struct access unproven) |
| dropbear 2026.94 + `rc/ssh.c` | ✅ Ran on the device (trial 1) | none |
| Web UI on the node | ✅ *AiMesh router detect* is normal (official shows it too) | none |
| Builds (CI + zeus01) | ✅ Green | none |
| Release | ✅ `ng1-r5.2.9`, `ng2-r5.2.9` public | NG3 after its trial |
| dnsmasq | ✅ 2.93 in NG2 | none |
| curl / miniupnpd / zlib / openvpn | ⏳ Planned | [PACKAGES.md](PACKAGES.md) |
| Merlin `384.14_x` rc/httpd port, WireGuard | ⏳ Planned | [PLAN.md](PLAN.md) Phase 4 |

## Hard constraints from the user

1. **One Blue Cave, no spare, no test environment.** Every flash is to the real device.
2. **Can't change the current configuration:** no rewiring, the node stays an AiMesh node, clients stay. (It turned out to be **already wired** to EBG15 `eth1`; the backhaul is the cable on official firmware.)
3. Therefore: official images go through the **AiMesh manual upload**. Custom images go **directly to the node** (SSH or the node UI) over Wi-Fi and must rejoin the mesh on their own. Recovery is **physical** (reset button / Rescue Mode). **The user can physically reach the device** (confirmed 2026-11-27).
4. **Ask before anything irreversible** (flashing, force-pushing, router setting changes). The user has approved each so far one by one, including trial boot 1.
5. zeus01 is shared with other services (k3s, containers): run builds at low priority and stop them when the user needs the box (they reboot it for maintenance).

## Fast local builds (zeus01)

LAN x86_64 box `zeus01` (SSH alias in `~/.ssh/config`; rootless Docker + SELinux). Tree in `~/bluecave-build/src`, image `bluecave-build` (from `docker/`), output in `~/bluecave-build/out`. Full build about 15 min, incremental 4–5 min.

```
docker run -d --name bluecave-builder --user 0 -e HOME=/home/builder -e TAR_OPTIONS=--no-same-owner \
  -w /home/builder --cpu-shares 256 -v $PWD/src:/home/builder/src:Z -v $PWD/out:/out:Z bluecave-build \
  bash -c 'cd src/release/src-lantiq && rm -f .config && nice make -k bluecave > /out/build.log 2>&1'
```

`rm -f .config` is needed for reruns (the saved one is broken, so `make bin` fails). Use `make -k` to see all failures in one pass.

## Access (no secrets here)

| What | How |
|---|---|
| Real IPs, hostnames, MACs, admin user | `private/NETWORK.md` (gitignored, local only) |
| Node SSH | Key `~/.ssh/bluecave_rsa` (RSA; in the EBG15 *Authorized Keys*). `ssh -p 2022 -i ~/.ssh/bluecave_rsa -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa <admin-user>@<bluecave-ip>` |
| Main router web UI | User signs in (Claude can't enter passwords). Session auto-logs out after 30 min |
| Main router SSH | Enabled LAN-only, **port 2022** since 2026-11-29 (AiMesh syncs it, so the node is on 2022 too). Kept on with the key until the firmware work is done, then turn it off |
| Browser | Claude in Chrome. The file upload tool is capped at 10 MB, so the 34.7 MB `.trx` must be selected by the user |

## Artifacts on disk (gitignored)

| Path | What |
|---|---|
| `backup/mtd-20261127-050147/` | **Full NAND backup** (mtd0–14 + `/jffs` + SHA256SUMS, 207 MB). **Not yet copied off the Mac.** Includes `calibration` (irreplaceable) and `nvram.txt` (plain-text passwords) |
| `backup/survey-20261127-050134.txt` | Hardware/firmware survey |
| `firmware/asus-384.46630/` | Official ASUS zip (sha256 `52e64f8a…b81102`), extracted `.trx` `BLUECAVE_3.0.0.4_384_46630-g3e43ad7.trx` (sha256 `c6a523ef…168f9a`), verified HDR0/XRX5/BLUECAVE |
| `out/` | Logs, CI logs (`out/ci/`), OpenSSL symbol analysis (`openssl-imports*.txt`, `not-in-35.txt`, …) |
| `src/` | macOS clone of the fork. **About 45 files are always "modified" (case collisions). Never `git add -A` there** |

## Gotchas learned the hard way

- The extracted official `.trx` had disappeared from `firmware/asus-384.46630/` (only the zip was left). It was re-extracted, with the sha256 checked against the recorded value. **Always re-check the hash before an upload.**
- The EBG15 LAN UI (`<main-router-ip>:8443`) has a self-signed certificate. Use the DDNS URL in Chrome.

- The fork clone `src/` now has a repo-local `user.email` (GitHub no-reply). The global `~/.gitconfig` is the personal gmail, so **check `git config user.email` in any new clone** before committing.
- Pushing from a scratch HTTPS clone hangs waiting for credentials. Push through `src/` (SSH remote): `git fetch <bare> <branch>` then `git push --force-with-lease=... origin FETCH_HEAD:refs/heads/<branch>`.
- Merlin packages may call ASUS functions that SWRT 5.2.9 lacks (`IS_PTCSRV_LOCKED`, `asus_openssl_crypt`). Gate them, don't stub them.

- `release/src-lantiq/Makefile` and `target.mak` are **symlinks** into `../src-rt/`. `sed -i` on the symlink fails; edit the real file.
- Kconfig **silently drops** undeclared symbols (`.config: trying to assign nonexistent symbol`), and the build still goes green. After a config change, grep the build log for the package you meant to build.
- The node's IP is **DHCP** and can change on reboot. Find it with a ping sweep plus `arp -an` for its MAC (`private/NETWORK.md`).
- Upstream packages bring **test private keys**, and GitHub push protection blocks them. Strip `*.pem`/`*.key` that contain `PRIVATE KEY` before committing.
- History rewrites in the fork: do them in a **bare clone** (the macOS worktree has case collisions).
- **Run `scripts/elfcheck.py <rootfs>` on every new image and diff it against a baseline image.** It caught a missing `libatomic.so.1` that would have taken down the backhaul. Extract a `.trx` rootfs: cut from the `hsqs` magic, then `unsquashfs` (e.g. in an `alpine` container).
- `docker ps --filter ancestor=` misses containers after the image is rebuilt. The build container is named **`bluecave-builder`**.
- `pkill -f 'scripts/build.sh build'` once killed the real build. Use `docker stop bluecave-builder`.
- macOS vs C-locale `sort` broke `comm`. Use `LC_ALL=C`.
- Merlin's `openssl10-compat` `_Exit(127)`s on uClibc. Don't reintroduce it.

## Open questions for the user

1. ~~Physical access~~: yes. ~~Step 0 method~~: retry the AiMesh upload (chosen 2026-11-27).
2. OK to flash the CI `bluecave-ng` image on the node (step 1), and when?
3. Copy `backup/` off the Mac (USB or trusted cloud).
4. Optional: buy a 3.3 V USB-UART adapter before any OpenSSL 3.5 image.
5. Later: turn off SSH on the main router and remove the key when done. Consider turning off *Web Access from WAN* (see `private/NETWORK.md`).
