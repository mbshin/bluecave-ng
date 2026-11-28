# Handoff — 2026-11-29

Snapshot for whoever picks this up next (human or agent). Read this first, then [PLAN.md](PLAN.md) and [LOG.md](LOG.md).

## TL;DR

- **Device:** one ASUS Blue Cave, a **wireless leaf AiMesh node** under an ExpertWiFi EBG15. **Now on official ASUS `3.0.0.4.384_46630-g3e43ad7`** (step 0 done 2026-11-27 18:10), back in the mesh. No custom image has been flashed.
- **Step 0 done** (attempt 2). Uploaded through EBG15 → Administration → Firmware Upgrade → BLUE CAVE → Upload, with the page kept open. The node received all 34,717,696 B at 18:09:49, shut down its services, rebooted at 18:10:37 and was back on `384_46630` at 18:13 (`re_mode=1`, `wlc_state=2` on both radios, same IP, AiMesh daemons running). Attempt 1 at 05:58 had stalled at 21.3 MB, most likely because the EBG15 session dropped. Log: `out/step0-attempt2b-*.log`.
- **First trial boot of our firmware done (2026-11-29):** the OpenSSL 3.5 image booted from bank A in 113 s and rejoined AiMesh over 2.4 GHz with SSH working, but **5 GHz didn't start** (the generated `hostapd_wlan2.conf` uses a fixed DFS `channel=60`; the official one uses `channel=acs_sta_mode`). Reverted to official bank B by reboot. Next: fix the RE-mode 5 GHz channel generation, then trial again. Bank A still holds the trial image.
- **Bank fallback rehearsed** (2026-11-27/29): `update_chk=3` booted bank A (official 384_32948) once, a power cycle brought it back to bank B (384_46630). So a custom image can be trialled with **one power cycle as the way back**. See [FLASHING.md](FLASHING.md) "Upgrade path and bank fallback".
- **OpenSSL 3.5:** branch `bluecave-ng-ossl35` now really builds OpenSSL 3.5 (needed a Kconfig symbol, `b06e8905b2`). **OpenSSL 3.5 image builds** at `9cf827ad65` (`out/zeus01/bluecave-ng-ossl35-9cf827a.trx`, sha256 `47c15bae…59e199`). The static loader check matches the 1.0 image symbol for symbol, after the missing `libatomic.so.1` was fixed. **QEMU smoke tests pass** (OpenSSL, TLS, gencert, hostapd/wpa_supplicant/openvpn load, dropbear keys, 1.0 ABI via the shim). Not flashed, never booted.
- **Firmware source:** `mbshin/bluecave-asuswrt@bluecave-ng` (head `10681c21c6`) has dropbear 2026.94, OpenSSL 3.5 (off) and the Blue Cave OpenSSL 1.0 shim.
- **CI:** the unchanged SWRT 5.2.9 `master` **builds green** (run `45895088817`, artifact `bluecave-993adeb230`). `bluecave-ng` failed at the dropbear link (ASUS hooks missing from SWRT). Fixed in `10681c21c6`. **Run `45966381209` is green** (built from the pre-rewrite ID `f543003ea0`, same tree): `3.0.0.4_BLUECAVE_R5.2.9_30001-gf543003.trx`, 36.3 MB, HDR0/XRX500/BLUECAVE, sha256 `3516d6d8…c58802`, in `out/ci/45966381209/`. **Not flashed. Do step 0 first.**

## State of each workstream

| Workstream | State | Next action |
|---|---|---|
| Step 0: official ASUS 384.46630 on the node | ✅ Done 18:10 (attempt 2). Step 1 **on hold** | Independent review said don't flash yet: see [REVIEW-STEP1.md](REVIEW-STEP1.md) for the conditions. Pre-flight done: node on bank B, bank A is the target, rootfs fits (264/282 LEBs) |
| CI firmware build | ✅ Baseline `master` green. ✅ `bluecave-ng` green (run `45966381209`, after the dropbear link fix `10681c21c6`) | Check `gh run list -R mbshin/bluecave-ng`. If red, `gh run download` the build log and grep `] Error` without `ignored` |
| Local Mac build | ⏹ Stopped (it used the old image without libltdl, so it would fail) | Optional: `scripts/build.sh image && scripts/build.sh build` (slow under emulation; CI is preferred) |
| dropbear 2026.94 + `rc/ssh.c` | ✅ Committed `9923cbafb5`, link fix `10681c21c6`, review fixes `f7b396110d` (CI run `45975183625`) | Flash test after step 0 (SSH start-up is the risk) |
| OpenSSL 3.5 | ✅ **Builds green** on branch `bluecave-ng-ossl35` (`9cf827ad65`): OpenSSL 3.5.9 + shim + libatomic. `scripts/elfcheck.py` equals the 1.0 baseline. Note: `hostapd`/`wpa_supplicant` (backhaul) link OpenSSL 3.5 here | Confirm with a clean CI build. Then boot-test only per [REVIEW-STEP1.md](REVIEW-STEP1.md) conditions (trial boot, UART advised) |
| Blue Cave openssl10 shim | ✅ Written `9bdc2e04ee` (36 symbols + `make check` for 151) | Compiles only with OPENSSL35. Then disassembly spot-check of the cfg_*/libvpn macros |
| Private OpenSSL 1.0.2u for Lantiq hostapd/wpa_supplicant | ⏳ Not started | Launch path: `fapi_wlan_wave_lib_common.sh` does `cp -s ${BINDIR}/hostapd /tmp/hostapd_<radio>` (a symlink), so use DT_RUNPATH on the binary or a wrapper at `${BINDIR}` |
| dnsmasq / curl / miniupnpd / zlib / openvpn | ⏳ Planned | [PACKAGES.md](PACKAGES.md) |
| Merlin `384.14_x` rc/httpd port, WireGuard | ⏳ Planned | [PLAN.md](PLAN.md) Phase 4 |

## Hard constraints from the user

1. **One Blue Cave, no spare, no test environment.** Every flash is to the real device.
2. **Can't change the current configuration:** no cable, no rewiring, the node stays a wireless AiMesh node, clients stay.
3. Therefore: official images go through the **AiMesh manual upload**. Custom images go **directly to the node** (SSH or the node UI) over Wi-Fi and must rejoin the mesh on their own. Recovery is **physical** (reset button / Rescue Mode). **The user can physically reach the device** (confirmed 2026-11-27).
4. **Ask before anything irreversible** (flashing, force-pushing, router setting changes). The user has approved each so far one by one.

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
