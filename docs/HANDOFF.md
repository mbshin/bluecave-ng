# Handoff — 2027-01-01 (NG25 permanent, not released)

Snapshot for whoever picks this up next (human or agent). Read this first, then [PLAN.md](PLAN.md) and [LOG.md](LOG.md).

## TL;DR

- **Device:** one ASUS Blue Cave, a leaf AiMesh node under an ExpertWiFi EBG15, **wired to EBG15 `eth1`** (its uplink port). Backhaul priority on the EBG15: **Ethernet first**.
- **Running NG25 permanently** since 2027-01-01 09:16: bank B = `BLUECAVE_NG25_R5.2.9-g082583f` (`update_chk=2`); **bank A = NG24** `BLUECAVE_NG24_R5.2.9-g6623799` (fallback: `uboot_env --set --name update_chk --value 0`, reboot; then set `health_enable=0`, NG24 has the sampler bug). Find the node by MAC (`private/NETWORK.md`).
- **Firmware source:** `mbshin/bluecave-asuswrt`, one branch per version, each built on the previous one: `bluecave-ng-ossl35` (NG1: OpenSSL 3.5.9 + 1.0 shim, dropbear 2026.94, 5 GHz RE fix) → `bluecave-ng2` (dnsmasq 2.93) → `bluecave-ng3` (curl, zlib, miniupnpd) → `bluecave-ng4` (openvpn 2.7.9, sqlite, busybox) → `bluecave-ng5` (kernel fixes) → `bluecave-ng6` (hostapd/wpa_supplicant fixes) → `bluecave-ng7` @ `1c8077d837` (lldpd + avahi fixes) → `bluecave-ng8` @ `e02e27921b` (WireGuard, DNSFilter, Merlin hooks, Other Settings) → `bluecave-ng9` @ `2764c764ef` (WireGuard page) → **`bluecave-ng10` @ `a9eacb4509`** (safe update check) → `bluecave-ng11` @ `85479fabe3` (WireGuard QR codes) → … → `bluecave-ng24` @ `6623799f3` → **`bluecave-ng25` @ `082583f4e`** (current; NG12–NG25 in [CHANGELOG](../CHANGELOG.md)). Kernel edits are done on zeus01 (macOS case-folding).
- **Releases:** ng1–ng4, ng7, ng8, ng10, ng11, ng12, ng14, ng17, ng20, [`ng23-r5.2.9`](https://github.com/mbshin/bluecave-ng/releases/tag/ng23-r5.2.9) (includes NG21, NG22) and **[`ng24-r5.2.9`](https://github.com/mbshin/bluecave-ng/releases/tag/ng24-r5.2.9) (Latest, 2026-12-11)**. The release workflow runs the 8 QEMU tests.
- **Builds:** zeus01 via `scripts/remote-build.sh <branch|sha>` (incremental ~4–5 min; `--full` ~17 min for anything flashed or released; elfcheck diff); GitHub **Release firmware (draft)** (~40 min, needs a branch or full SHA). QEMU tests in `scripts/qemu-smoke/`.
- **Trials:** `scripts/trial-boot.sh` (either bank, dry run first) + `scripts/trial-capture.sh` (6 h capture under `backup/`).

## Next session first

1. **Finish the `ng25-r5.2.9` release.** The user approved publishing it if the checks pass. Release run [53061071954](https://github.com/mbshin/bluecave-ng/actions/runs/53061071954) was still building at 2027-01-01 09:35; it ends as a **private draft**, and nothing publishes it automatically.
   - Check: run succeeded, 8/8 QEMU tests (`qemu-smoke.txt`), `elfcheck.txt`, nothing new in `cve-report.txt`, `imgdiff.txt` against ng24 explained.
   - Compare the draft image with the one on the device (`out/zeus01/082583f4ed/`, sha256 `2ccef4bc…`) using `scripts/imgdiff.py` (needs `unsquashfs`; run it in an Alpine container).
   - Notes: `private/ng25-release-notes.md` (local); fill in `@IMAGE@` and `@SHA@`. Publish as Latest, then change "not released yet" in README, CHANGELOG, PLAN, docs/README and here.
2. **Offline alert:** the user still has to switch it on for the Blue Cave in their home monitoring. After that, delete the unused Mac alert in `~/Library/Application Support/bluecave-alert/` (tested, never installed).
3. **Watch NG25:** did the short drops stop? If not, suspect the power adapter or the cable.
4. **Ideas, not decided (NG26):** reboot after a long CPU stall, test the guard's reboot on the device, find out why the APs restart so often, fix the "five days" comment in `rc/wifi_guard.c`.
5. **Owner:** copy `backup/` off this Mac (encrypted: it holds passwords), create the release signing key.

## Outage 2026-12-26 to 12-31: Wi-Fi firmware crash

- **What the log shows:** the reboot at Sat 03:00 on 12-26 was the weekly reboot schedule (`reboot_schedule=00000010300`), not a fault. After it, the vendor Wi-Fi firmware crashed (`APP_FATAL`) at 06:55, 07:05 and 07:09; from the third crash the system stalled (RCU stalls, no watchdog heartbeat, log lines held back for up to 90 min), and reloading the Wi-Fi firmware failed twice (`HW_LOAD_FIRMWARE failed(-2)`). Last log line: 09:14:03. The node's own log stops there until the boot on 12-31 ~17:36 (the user rebooted it). **Correction 2027-01-01: it was not down for those five days.** Home monitoring (a LAN scan about every 10 min) shows three real drops: 12-26 07:22–10:52 (matches the crashes and stalls above) and 12:42–13:42, and 12-31 13:12–13:32, when its web page also hung. 13 single missed scans in between may not be real outages. "Reachable" only means it answered the scan, not that Wi-Fi worked. Watch whether the gaps stop with NG25.
- **After the reboot on 12-31:** NG24 came back normally; replaced by NG25 (below).
- **Cause (corrected; an earlier version of this page said "probably not an NG regression"): most likely our own Health sampler**, added in NG15 (`596683d7f3`, released since ng17). `health_sample` runs `iwpriv <radio> gTemperature` every 5 min (`rc/health.c` `radio_temp()`). The crashes at 06:55:00 (wlan0 stopped 3 s before) and 07:05:01 (wlan2 stopped 29 s before) both start with that request timing out (message `0x42C`, assert group 29 / file 23 / line 1435). The same request and assert occur at 12-07 04:20:00 in the trial 22 capture (recovered).
- **Not proven:** that those two crashes led to the full hang. One CPU stalled about 20 s after the second recovery, and the third crash (07:09:57) has a different assert (48/0/139). **Unknown:** why the node's APs were stopped and started so often that morning (often about every 10 min).
- **Official firmware:** its one recovery (2026-11-29) had a different request (`0x442`) and assert (7/10/121), so it is not the same fault.
- **Why it didn't recover by itself:** not known. No panic was logged, so `panic=1` didn't apply; the log stopped while the node was still partly alive.
- **Workaround:** `nvram set health_enable=0; nvram commit; service restart_health` (or *Tools → Health*); survives a reboot.
- **NG25** (`bluecave-ng25` @ `082583f4ed`): trial 26 clean (6 h, 72 samples, no crash, stall or reboot; 14.5 h up at commit), **permanent on bank B** since 2027-01-01 09:16. **Not released yet**: approved, release build running (see *Next session first*). Not tested: the guard's reboot, and a radio restart at the exact moment of a sample.
- **What NG25 changes:** no Wi-Fi temperature reads in `health.c`; guard the stock `gTemperature` call in `httpd/sysinfo.c` (System Information page); reboot the node when the Wi-Fi recovery fails, as a backup. Logs: `backup/outage-20261231/` (gitignored). The next scheduled reboot is Sat 2027-01-02 03:00.
- **SSH:** port **2022**. Open one connection at a time: several at once are reset by the brute-force protection.

## State (2026-12-11): round finished

(Superseded by NG25, above.) The user chose to stop after NG24 ("ng23 + NG24, then stop").

- **Device (then):** NG24 permanent on bank A since 04:54, NG23 on bank B. Trial 25 capture `backup/trial25-20261211`: 1 h clean (11 samples). ECDSA SSH host key kept as is (user: "Keep as is"); the ng24 notes tell other users how to regenerate it.
- **Releases:** **`ng24-r5.2.9`** (Latest, sha256 `0badc0df…`, run 48632874686) and `ng23-r5.2.9` (NG21–NG23, sha256 `e032b406…`), both published 2026-12-11; each release image = the trialled one per imgdiff (0 unexplained).
- **Firmware source:** `bluecave-ng24` @ `6623799f3` on the fork (dropbear 2026.95, curl 8.24.0, dbus/libid3tag fixes, 4 kernel backports on top of NG23).
- **CVE state** (ng24 release report): outside the kernel only the 14 needs-review records (13 BlueZ in the prebuilt bluetoothd, dnsmasq OSV-2022-312); kernel ~21 needs-review with reasons (docs/CVE-WAIVERS.md). `data/kernel-cve-files.json` refreshed from vulns.git `0aa7ab527` (2026-12-10).
- **If work resumes:** rerun the recount (`out/ng24-cve/` shows how: sbom.py + kernel-files.py + cvecheck.py against the newest image, in a container on zeus01). Open decisions for the user: remove Bluetooth entirely (only used for phone-app setup after a factory reset), the release signing key (docs/SIGNING.md), a WPA3 test; turn off SSH on the main router when done.
- **zeus01:** cleaned; only `coord/`, `docker/`, `kwork` (at `bluecave-ng24`), `repo.git`, `out/`, `trees/6623799f31`, `warm` and remote-build's own files remain (291 GB free). Old scratch scripts are in `coord/archive-scratch-texts-*.tgz`. The old `~/bluecave-build/src` tree mentioned under "Fast local builds" below was removed: use `scripts/remote-build.sh`.
- **Load average** ~8 with both wireless backhauls up (wlc 2/2): each mtlk driver thread sits in D state. Not a regression.

## History (2026-12-04 to 12-07)

- **NG8 permanent and released** as ng8-r5.2.9. Trial 11: 6 h capture clean (`backup/trial11-20261203/`); `wireguard.ko` load and `wg0` create/configure checked by hand. NG7's 6 h capture got ~1 h 55 min (23 samples, clean) before the NG8 trial replaced it; added to the ng7 notes.
- **NG8 history:** Merlin hooks `34ceb5b1c`, Other Settings page `8e4ef7c17`, WireGuard `b6df0c83a` + `4f1838192`, DNSFilter `3f0912359` + `e02e27921`, NG8 label `1be7acfbb`. WireGuard and DNSFilter came from parallel agents on `ng8-wireguard` / `ng8-dnsfilter` (shallow zeus01 worktrees `kwork-wg`, `kwork-dnsf`), applied as tree diffs.
- **Open (needs the user):** a WireGuard handshake with a real peer (router mode, or a test client on the LAN); DNSFilter in router mode; open *Tools → Other Settings* and *LAN → DNSFilter* in a browser (the user logs in). Known risk: `wireguard_firewall()` sits before the `leave:` label in `start_firewall`.
- **NG9 in progress** on `bluecave-ng9` @ `2764c764ef`: WireGuard web page `f4659ee9a` (Advanced_WireGuard.asp, rc `wg_sync_clients()`, new nvram `wgs_dns`/`wgs_endpoint`/`wgs_clients`/`wgs_state`; rc_support flag moved out of the SmartDNS `#if`) + NG9 label. Full build OK (`out/zeus01/2764c764ef/`, sha256 `7a235770…`), elfcheck identical, all 7 QEMU tests pass; page JS unit-tested in node, `wg_sync_clients` tested on the build host with a fake `wg`. Trial 12 (NG9, 2026-12-04 05:49–11:54): 6 h capture clean (72 samples, segv 0, no oops, free flat); the 5 GHz backhaul stayed down (`wlc=2/3`), 2.4 GHz and the cable up. The node then rebooted on its own ~03:00 on 12-05 (back to NG8) and **got a new DHCP address**: find it by MAC if the old one stops answering.
- **NG10 permanent and released** (user chose "Permanent + release now" at ~1.5 h of trial 13): `update_chk=0` on bank A 14:15; ng10-r5.2.9 published ~15:50 (GitHub image `e41a9adf…` vs trialled `6f901ef1…`: dates/hosts/order only). First release run failed in the new QEMU step (avahi test used `ip netns add`, blocked by AppArmor on GitHub runners); test fixed (`04375c2`), re-run passed. Trial 13's 6 h capture finished clean (`backup/trial13-20261205/`: 72 samples, no reboot, segv 0, no oops, free 346–359 MB); added to the ng10 notes.
- **NG11 permanent** (trial 14 from 18:42, user: "ng11 permanent" at 19:13 after ~30 min clean): `update_chk=2`, NG11 on bank B, **NG10 on bank A is the fallback** (NG8 no longer on the device). Device checks passed (see LOG). Load ~6 vs NG10's 3.7 matches NG9's trial with the same `wlc=2/3` backhaul state (CPU 67 % idle); not NG11. 6 h capture clean (`backup/trial14-20261205/`: 72 samples, no reboot, segv 0, no oops, free 346–353 MB, avg load 5.8 with `wlc=2/3`). User chose "Release after the 6 h check": **ng11-r5.2.9 published** 01:25 on 12-06 (run 47538293743, sha256 `8a02a0bb…`). vs the trialled `dd90bae4…`: only build dates/hosts, file order, `dh2048.pem`, libical; `.text` differences in smbd/libshared/libical are all in 16-bit immediates (string addresses shifted by different-length build strings), no opcode/register change.
- **NG10** on `bluecave-ng10` @ `a9eacb4509` (on top of NG9): `firmware_check_update` on NG builds asks `api.github.com/repos/mbshin/bluecave-ng/releases/latest` (verified TLS, UA `bluecave-ng-update-check`, no POST) instead of SWRT's `update.paldier.com` (posted the model name, `SSL_VERIFYPEER 0`); `swrt_webs_upgrade.sh` refuses on `*_NG[0-9]*` so the Update button / AiMesh upgrade can't flash SWRT or ASUS firmware. Tag parser host-tested with json-c. NG10 label in both `src-lantiq` and `src-rt` Makefiles (NG9 had only bumped `src-lantiq`). Full build OK (`out/zeus01/a9eacb4509/`, sha256 `6f901ef1…`), elfcheck identical, 7/7 QEMU tests pass; the image's curl + CA bundle fetch the GitHub API with verified TLS under QEMU. **Proposal to the user:** release NG9+NG10 together as ng10 after an NG10 trial (NG9 still has the SWRT update check).
- Release workflow now runs the 7 QEMU tests before the draft (`fbdadca`).
- Wireless backhaul alongside the cable: varies per boot regardless of firmware (NG8 seen with both `wlc=2/2` and `3/3`); AiMesh/EBG15 decides. Not a firmware issue.
- **NG11** on `bluecave-ng11` @ `85479fabe3` (user: "Later, as NG11"): QR code per WireGuard client config; qrcode-generator 2.0.4 (MIT) vendored unmodified as `www/js/qrcode.js` (the build minifies it to 39 KB; tested both copies in node). Full build OK (sha256 `dd90bae4…`), elfcheck identical, 7/7 QEMU. On trial (trial 14); release notes drafted in the session scratchpad (`ng11-notes.md`: fill in SHA-256, 6 h result, browser check). The browser check of the QR codes needs the Chrome extension connected and the user logged in.
- **NG12** on `bluecave-ng12` @ `68fc8111ff` (user asked for it, 2026-12-05 19:20): `ng_show_result()` in `Advanced_FirmwareUpgrade_Content.asp` replaces the "New Firmware Available" dialog (and the AiMesh node table) on NG builds with a message and a link to `releases/tag/<tag>`; tag taken from `webs_state_info` after the last `_`, must match `^ng[A-Za-z0-9.-]+$`. Tested in node with a stand-in DOM; whole page script passes `node --check`. NG12 label in both Makefiles (`a7bf7c007` + `68fc8111f`). Full build OK (`out/zeus01/68fc8111ff/`, sha256 `737b64b8…`), elfcheck identical, 7/7 QEMU, the page as built into the image passes `node --check`. **NG12 permanent** (trial 15 from 03:32 on 12-06; user chose "NG12: permanent + release" at 04:19 after ~43 min clean): `update_chk=0` on bank A, **NG11 on bank B is the fallback** (NG10 no longer on the device). Released as ng12-r5.2.9 at 1 h 28 min; its capture was stopped at 1 h 43 min (21 samples clean) for the NG13 trial; notes updated. Load ~8 with `wlc=2/2` throughout. Device checks passed (see LOG); 6 h capture `backup/trial15-20261206/` ends ~09:35.
- **NG13 in progress** (user: "apply all suggested", 2026-12-06): audit of the node's listening ASUS services found a router-mode login bypass in SWRT's httpd (details in the private notes / the ng13-sec commits; on the node the AiMesh check redirects it, probed read-only). Keep exploit details out of public docs until released. Four agents on zeus01 worktrees `kwork-sec`, `kwork-led`, `kwork-ntp`, `kwork-dot` (branches `ng13-*`) finished; cherry-picked into **`bluecave-ng13` @ `f806bd12d`** (pushed to the fork; one conflict in `rc/ntp.c`, kept both the LED and ntpd hooks). Full build OK (`out/zeus01/f806bd12df/`, sha256 `ea9a45c7…`, image +168 KB), elfcheck identical, 8/8 QEMU (incl. `stubby-dot`: real DoT through the image's stubby); image's busybox ntpd answered an NTP query under QEMU (mode 4, stratum 1). All NG13 pages/flags present in the image. **Trial 16 running** (user: "Trial NG13 now", 05:19 on 12-06): NG13 in bank B (NG11 overwritten; volume grew to 276 LEBs), booted once, `update_chk=0` so any reboot returns to NG12 on A. Device checks passed incl. LED off/on/schedule (see LOG). 6 h capture `backup/trial16-20261206/` ends ~11:20. Next: report; permanent/release only on the user's choice. Notes: IFTTT/Alexa linking breaks (token page needs login); printer servers default off (`usb_printer_srv`); NTP server and DoT are router mode only; the DoT agent built `bluecave-build` image and openssl-3.5 in `kwork-dot` (untracked leftovers there).
- **NG14** (user: "apply all suggested", then "one release" with NG13): agents on zeus01 worktrees `kwork14-ports`, `kwork14-wgc`, `kwork14-usb`, `kwork14-extras` (branches `ng14-*` from `bluecave-ng13`), cherry-picked into **`bluecave-ng14` @ `bab09de62`** (pushed to the fork), plus `769f3cb5f` (WireGuard server masquerade re-added after the nat restore) and the NG14 label. Full build OK (`out/zeus01/bab09de62d/`, sha256 `2ecf566c…`, 16 KB smaller than NG13), elfcheck identical, 8/8 QEMU; image has pcre 8.45 (`libpcre.so.1.2.13`, no 8.31 left), the new libxml2 (no 2.7.7 strings), the WireGuard client pages, `sshd_bfp`/`message_loglevel` UI, `wave_logserver` gate; the image's lighttpd refused `/img../secret.txt` with 403 under QEMU. **Trial 17 running** (user: "Trial NG14 now", 06:32): NG14 in bank B, `update_chk=0` (any reboot returns to NG12 on A); device checks passed (see LOG); 6 h capture `backup/trial17-20261206/` ends ~12:35. Then one release `ng14-r5.2.9` (NG13 + NG14) on the user's OK. Scratch/test harnesses: `~/bluecave-build/ng14-*-scratch/` on zeus01. Notes: infosvr off on nodes hides the node from ASUS Device Discovery; SSH BFP counts LAN connections too; WireGuard client IPv4 only.
- **NG15** (user: "All six"): worktrees `kwork15-{backup,health,sign,samba,adblock,wgc6}` on zeus01 (branches `ng15-*` from `bluecave-ng14`), cherry-picked into **`bluecave-ng15` @ `4158fb8b0`** (pushed). Conflicts were additive only (resolved with `~/bluecave-build/coord/old/keepboth.py`, which prints each block). Full build OK (`out/zeus01/4158fb8b02/`, sha256 `b1eac9ad…`, 352 KB smaller than NG14), elfcheck identical, 8/8 QEMU; `ngbackup`/`health_sample`/`adblock` applets and pages present; signature check not compiled in (no key yet, as designed); the image's smbd reports 3.6.25 and served a file over SMB1 under QEMU (share mode with samba 3.6 uses `security = user` + guest auth, so SMB2 works there; a hand-written `security = share` config can't do SMB2). Findings: samba's smbpasswd was called through a shell (root command injection via account names/passwords), fixed; NG14's claim that CONNMARK was missing was wrong (`CONFIG_NETFILTER_XT_CONNMARK=y`); 3.10 IPv6 `throw` routes don't fall through, so the IPv6 table copies main. Signing: workflow and scripts on main (`3feea53`, hardened `10e3068`); activation needs the owner's key (docs/SIGNING.md); `trial-boot.sh` now needs `--unsigned` for own builds. Not yet: UI for `smbd_protocol`/`smbd_ntlmv1`.
- **NG16** (user: "go all"): branches `ng16-{ssh,harden,slim,smbui,traffic,wpa3}` merged into **`bluecave-ng16` @ `c5af710d0`** (pushed; additive conflicts in firewall.c/defaults.c resolved with `keepboth.py`). Full build OK (`out/zeus01/c5af710d01/`, 34.9 MB), 8/8 QEMU; elfcheck: only the expected lighttpd removals and `urlfilterd`'s `libnfnetlink` (already unrunnable). WPA3 needs a separate build with `NG_WPA3=y` and an approved on-device test. **Open:** netatalk 3.0.5 (CVE-2018-1160 pre-auth RCE, Time Machine, off by default) and minidlna 1.2.1 (CVE-2020-28926/12695, 2022-26505; starts with any USB disk): the fix agent was stopped by the model's safeguards; `kwork16-media` has its partial uncommitted changes (do not use unreviewed). Options: turn off TIMEMACHINE and default `dms_enable=0`, or apply upstream patches in another session. CI: `af360d4` (imgdiff/SBOM/OSV); first CVE report shows many open items in samba 3.6, netatalk, expat 2.0.1, busybox, curl, glib worth triaging.
- **NG17** (permanent on bank B since 13:58): `bluecave-ng17` @ `6eaea28b5` (pushed): expat 2.11.0, curl 8.23.0, busybox/libevent/lldpd/samba fixes, media server default off, no Time Machine, avahi watchdog (`mdns_check`), own DNS via dnsmasq after NTP (`rc/localdns.c`, `ng_local_resolver`, WAN list kept in `/tmp/resolv.wan`), stripped toolchain libs. Full build OK (`out/zeus01/6eaea28b52/`, 33.4 MB), elfcheck: only the netatalk plugins gone, 8/8 QEMU. **NG17 permanent** (user: "permanent now", 13:58: `update_chk=2` on bank B; NG12 on A is the fallback; trial 19 started 10:18): device checks passed incl. avahi still up at 5 min; 6 h capture ends ~16:25. **Release builds must be `--full`**, and **don't push workflow changes during a release run** (403 on tag creation). Open: WPA3 test image (needs the user and a WPA3 device), netatalk/minidlna proper patches (not in this session), uClibc resolver itself (mitigated in router mode only).
- **NG18** (user: "apply all suggested", 2026-12-06): `bluecave-ng18` @ `407573149` (pushed to the fork) = six agent branches `ng18-{kernel,net,ssl,bt,sys,media}` (worktrees `~/bluecave-build/kwork18-*`, scratch `ng18-*-scratch` with test scripts and `ng18-*-waivers.md`; waiver rows cite the branch shas, remap to the merged ones). Full build OK (`out/zeus01/407573149c/`, 31.2 MB, sha256 `de99a453…`), elfcheck same as NG17, 8/8 QEMU, waivers merged. **Trial 20 running** (15:42, bank A; NG17 permanent on B is the fallback; NG12 is no longer on the device): device checks passed, 6 h capture ends ~21:45. Next: permanent/release only on the user's choice. Untested off-device: kernel boot (backports + ATM off), real PPPoE, bluetoothd on dbus 1.14, SSDP of minidlna 1.3.3. Decisions taken: keep the unmerged OpenSSL DTLS fix (drop when a 3.5 release has it); dnsmasq tracks upstream master (VERSION still 2.93).
- **NG19**: `bluecave-ng19` @ `84aff3959` (pushed) = `ng19-{helpers,wifi,busybox,static}` from `407573149`; built (`out/zeus01/84aff39592/`, 30.6 MB), elfcheck = NG18, 8/8 QEMU.
- **NG20**: `bluecave-ng20` @ `c6b1130ad` (pushed) = NG19 + `ng19-tcp` (23 kernel commits incl. BlueBorne); built (`out/zeus01/c6b1130adb/`), 8/8 QEMU. **Trial 21 running** (18:15, bank A; NG17 permanent on B is the fallback; NG18 trial stopped at 1 h 5 min clean): kernel boots, device checks passed; 6 h capture ends ~00:20. Next: permanent/release on the user's choice. Not testable on the node: router-mode helpers (modprobe on/off), smartdns verification, FTP helper reload. Watch on the trial: wireless backhaul reconnect (wpa_supplicant PMKSA change).
- **NG20 permanent** on bank A since 18:55 (`update_chk=0`; NG17 on B is the fallback); **ng20-r5.2.9 published** (Latest, run 47635662619, sha256 `5796be05…`, includes NG18/NG19; image = trialled one per imgdiff); 6 h capture `backup/trial21-20261206` ends ~00:20.
- **NG23**: `bluecave-ng23` @ `965ac196d` (pushed; NG22 + 6 kernel fixes from agent `ng23-kleft`), waivers "## NG23"; full build OK (`out/zeus01/965ac196dd/`, sha256 `271f0d32…`), elfcheck = NG22, 8/8 QEMU; trial on the user's choice. After NG23 the kernel has ~20 records left, all needs-review with reasons (reworks or prebuilt-module layouts).
- **NG22** (started 04:40): merged as `bluecave-ng22` @ `7f337d41d` (pushed, 102 commits + label), waivers in CVE-WAIVERS "## NG22"; full build OK (`out/zeus01/7f337d41d8/`, sha256 `8a4ed54a…`), elfcheck = NG21, 8/8 QEMU. **Trial 23** on bank A since 05:53: **6 h clean** (72 samples, `backup/trial23-20261207`; no reboot, oops or segfault, wlc 2/2, free 351–357 MB; load ~7.9 is the extra `mtlk_wlan3` D-state thread, as on NG20); bridge-nf switches read 0 on the node. **NG22 permanent on bank A since 2026-12-11** (`update_chk=0`, user: "NG22 permanent"; 3.9 days up on the trial boot, no oops or segfault); NG21 on B is the fallback. Release: user chose "Not yet" (release after NG23 has its own trial). Agents were `ng22-{cifs,knet2,usbfs,klocal}` on `bluecave-ng21` @ `3f2ae6a18`; inputs `out/ng22-cve/` (256 kernel records open). Old build trees removed; only `trees/3f2ae6a182` (NG21) kept.
- **NG21** (user: "goall", 2026-12-06 19:00): merged as `bluecave-ng21` @ `3f2ae6a18` (pushed; misc+knet+btk+kfs, 103 commits), waivers in CVE-WAIVERS "## NG21"; full build OK (`out/zeus01/3f2ae6a182/`, sha256 `6cac5301…`), elfcheck = NG20, 8/8 QEMU; **NG21 permanent on bank B since 05:45** (`update_chk=2`, user: "permanent"; NG20 on A is the fallback); trial 22 started 04:15 (user: "Trial NG21 now"), capture `backup/trial22-20261207`; NG20 6 h check finished clean (72 samples). Untested on hardware: KNOB key-size read (BR/EDR), Just Works confirmation change, USB/squashfs fixes. worktrees `~/bluecave-build/kwork21-{btk,bluez,knet,kfs,misc}` (branches `ng21-*` on `c6b1130ad`), scratch `ng21-*-scratch`, brief in the session scratchpad (`ng21-common.md`, derived from the NG19 one). Inputs: `out/ng21-cve/` (cvecheck of the NG18 SBOM with waivers through NG20; `kernel.tsv`). Old scratch scripts: `~/bluecave-build/coord/archive-scratch-texts-20261206.tgz`. BlueZ agent (done, no commits): the prebuilt bluetoothd can't be rebuilt, `profiles/aqis/bleencrypt` (ASUS BLE setup) is missing from the tree; its waiver file moves CVE-2021-3588 and CVE-2021-43400 to not-applicable. Trial 21 note: `wlc=2/3` (5 GHz stopped by AiMesh path reselection) is normal on this node.
- Security catch-up for the node is done: everything that runs on an AiMesh node and faces the network has been updated or patched (kernel, Wi-Fi, SSH, OpenSSL, lldpd, avahi). Remaining old packages only run in router mode or for USB services.
- The node's own web page shows *Unable to connect to the Parent AP* after the AiMesh detect step; the EBG15's node list showed it online (with NG7), so this is the node page's check, not a connection problem.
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
| Device | NG25 on bank B (permanent), NG24 on bank A (fallback) | Finish the ng25 release (see *Next session first*) |
| 5 GHz on RE node | ✅ Fix `9168c9d4e7`, verified on the device (trials 2–10) | none |
| OpenSSL 3.5 | ✅ Since NG1, on the device | Watch VPN / Let's Encrypt / DDNS / DPI paths (blob struct access unproven) |
| dropbear 2026.95 + `rc/ssh.c` | ✅ Since NG1 (2026.95 in NG24) | none |
| Web UI on the node | ✅ *AiMesh router detect* is normal (official shows it too) | none |
| Builds (CI + zeus01) | ✅ Green | none |
| Release | ✅ `ng1`–`ng4`, `ng7`, `ng8`, `ng10`, `ng11`, `ng12`, `ng14`, `ng17`, `ng20`, `ng23`, `ng24-r5.2.9` (Latest) public | none |
| dnsmasq / curl / zlib / miniupnpd / openvpn / sqlite / busybox | ✅ NG2–NG4 | none |
| Kernel, hostapd/wpa_supplicant, lldpd, avahi security fixes | ✅ NG5–NG7 | none |
| NG8: WireGuard, DNSFilter, Merlin hooks, Other Settings | ✅ Released ng8-r5.2.9, permanent on the device | Handshake / router-mode tests with the user |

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
