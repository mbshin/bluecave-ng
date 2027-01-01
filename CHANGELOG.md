# Changelog

Firmware changes are in [mbshin/bluecave-asuswrt @ `bluecave-ng`](https://github.com/mbshin/bluecave-asuswrt/tree/bluecave-ng). They're measured against the base **SWRT 5.2.9** (`993adeb230`, ASUS 384 GPL, kernel 3.10.104).

## [ng25-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng25-r5.2.9) — 2027-01-01 — NG25 (`bluecave-ng25` @ `082583f4e`)

- **Fix: the Health page could crash the Wi-Fi firmware** (ng17 to ng24). Its 5-minute sampler read the Wi-Fi chip temperature; if a radio was being restarted at that moment, the vendor firmware crashed. The author's unit stalled on 2026-12-26 after two such crashes and dropped off the network several times until it was rebooted on 12-31. Health and System Information no longer read it; the CPU temperature stays
- **Wi-Fi guard**: if the driver fails to recover the Wi-Fi firmware, the router reboots itself, at most once an hour. `ng_wifi_guard=0` turns it off. Detection tested on the log of the 2026-12-26 failure; the reboot has not been triggered on the device

Tested: 6 h clean (72 samples), then permanent; loader check identical to NG24, 8/8 QEMU tests; release image = trialled one per imgdiff (0 unexplained). The CVE report lists 72 open entries outside the kernel (14 for ng24, same package versions); the new ones are not reviewed yet

## [ng24-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng24-r5.2.9) — 2026-12-11 — NG24 (`bluecave-ng24` @ `6623799f3`)

- **dropbear 2026.94 → 2026.95**: CVE-2026-146431 (ECDSA signing timing leak: a host or user ECDSA key could be recovered over the network from about 1–2k signatures on 32-bit), plus the other 2026.95 fixes (authorized_keys permission check regression, `permitopen`/`restrict` now also cover unix stream forwards, scp setuid/escaping fixes, `getusershell()` overflow, channel and ECC point validation). Existing host keys are kept; new ECDSA host keys are P-384
- **curl 8.23.0 → 8.24.0** (19 CVEs). Upstream dropped NTLM (`--enable-ntlm` removed; nothing in the firmware sources uses it) and the OpenSSL common-name fallback: servers need a subjectAltName
- **dbus**: CVE-2026-143951 (a forged signal could complete a pending method call in libdbus clients) and CVE-2026-143952 (dbus-daemon) backported from 1.16.6
- **libid3tag**: id3_parse_latin1() size overflow (CVE-2026-145361; USB media server only)
- **Kernel**: ext4 xattr out-of-bounds memmove (CVE-2026-143477), `IPV6_ADDRFORM` socket option removed as upstream did (CVE-2026-143466; nothing in the image uses it), L2CAP EFS (CVE-2026-143770), ip6mr info leak (CVE-2026-143583)
- samba 3.6.25: the four new records (AD DC, winbind, reauthentication, SMB3 signing) don't apply to this build

## [ng23-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng23-r5.2.9) — 2026-12-11 — NG23 (`bluecave-ng23` @ `965ac196d`; includes NG21 and NG22)

### NG23 (`965ac196d`)
- **Kernel**: the last open records with a safe 3.10 fix: fcntl SIGIO/SIGURG to process groups under RCU (CVE-2026-52946), UDP lookup falls back to the primary hash when the secondary lookup misses (CVE-2024-57974), mac80211 TX failure path (CVE-2026-98325), signal job control, mqueue notification cleanup, ubifs error path

### NG22 (`7f337d41d`)
- **Kernel, 101 commits**: CIFS client response parsing and bounds (23; only SMB1 is built, mounts only when an admin sets `cifs1`/`cifs2`), networking (IPv6 address/device teardown races reachable from router advertisements, MLD timers, routing-rule and sysfs checks, UDP wildcard bind, flow-label sharing check and lifetimes; 20), USB/SCSI/block/MTD/UBI and ext4/ext2/jbd2/ubifs (50, including usb-serial disconnect races and ext4 inline-data paths), core kernel (9, including the in-the-wild POSIX CPU timer bug CVE-2025-38352)
- **Bridge netfilter off in AP/node modes**: bridged frames no longer go through iptables/ip6tables and conntrack on a node (it has no such rules; router mode already did this), removing the CVE-2024-27415 code path

### NG21 (`3f2ae6a18`)
- **Kernel, 101 commits**: Bluetooth KNOB mitigation (BR/EDR encryption key size read, minimum 7 bytes; CVE-2019-9506) and 27 more Bluetooth fixes; an unsolicited classic-Bluetooth "Just Works" pairing now needs bluetoothd's confirmation; networking (22: raw-socket ICMP, IGMP, SIP NAT stack overflow, u32 classifier used by QoS, cfg80211 scans, USB network adapters); filesystems, USB and partition parsers that a plugged-in disk or device reaches (47: ext4, ext2, Mac partitions, squashfs, jbd2, USB hub/cdc-acm/option/usblp)
- **openvpn 2.7.9 → 2.7.10** (CVE-2026-142094: a UDP packet from 0.0.0.0 could crash the server before authentication; CVE-2026-142125; CVE-2026-135412)
- BlueZ's prebuilt bluetoothd can't be rebuilt (ASUS's BLE setup code is not in the GPL tree); its records stay open, Bluetooth is off after setup since NG18

Tested: NG20 6 h clean; NG21 1 h 30 min clean, then permanent; NG22 6 h clean, then permanent; NG23 48 min clean (10 samples), permanent after 23 min; release image = trialled one per imgdiff (2314 identical, 0 unexplained). Each: full build, loader check identical to the previous NG, 8/8 QEMU tests; agents ran their changes in QEMU test kernels where practical (ext4/ext2 mounts, CIFS against Samba, IPv6 and socket checks, signals and locks). Kernel CVE records open: 692 before NG21, about 20 after NG23 (each with a reason).

## [ng20-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng20-r5.2.9) — 2026-12-06 — NG20 (`bluecave-ng20` @ `c6b1130ad`; includes NG18 and NG19)

### NG20 (`c6b1130ad`)
Kernel (23 backports, network-reachable or Bluetooth):
- **TCP/IP**: ACK of unsent bytes (CVE-2023-52881, the new field sits in existing `tcp_sock` padding so the struct keeps its size for the binary modules), challenge ACK for RSTs in SYN-RECEIVED, fragment reassembly (GSO state, partially authenticated reassembly), ICMP/UDP route-lookup fixes, IPv6 extension header and AH6 bounds, LLC (`587562050`…`368d6fab9`)
- **Bluetooth**: BlueBorne (CVE-2017-1000251), CVE-2017-1000410, CVE-2019-3459/3460, CVE-2020-12352 and five L2CAP state checks; af_unix GC race (CVE-2024-26923). KNOB (CVE-2019-9506) still open (NG21)

### NG19 (`84aff3959`)
- **Conntrack helpers as modules**: SIP, H.323, RTSP and FTP helpers (and their NAT parts) are loadable modules; a node loads only FTP, router-mode firewall loads the others when enabled (`ddf0bda13`, `7b9bac553`)
- **hostapd / wpa_supplicant 2.6**: PMF STA entry kept on unprotected Authentication (CVE-2019-5062), PEAP requires Phase 2 (CVE-2023-52160), PMKID from message 1/4 only for the matching network (CVE-2026-78807)
- **busybox tar**: deferred link creation, unsafe link targets and listed file names (CVE-2011-5325, CVE-2025-46394 and related); settings-restore archive check updated
- **smartdns** built from source (was a static prebuilt), and DoT/DoH upstream certificates are checked once the clock is set (`ng_smartdns_verify=0` turns the check off) (`08fe2b0a4`, `2ac6f2009`)
- libical: only libical and libicalvcal installed

### NG18 (`407573149`)
- **Kernel**: 32 backports covering 34 CVEs (SIP/H.323 conntrack and NAT parsers, IPv6 extension headers and RA/MLD, PPP/PPPoE, slhc, L2TP, cfg80211, L2CAP length checks); ATM support off (no DSL on the Blue Cave)
- **OpenSSL 3.5.9 → 3.5.10**, plus the unreleased DTLS handshake-fragment fix (CVE-2026-95690); **dbus 1.8.8 → 1.14.10** with the 1.16.4 security fixes
- **Bluetooth off once the router is set up** (`ng_bt_keep=1` keeps the stock behaviour); bluetoothd loads only the plugins Blue Cave uses; 15 unused BlueZ tools no longer shipped
- **uClibc resolver** fixes, rebuilt into the toolchain's `libc.so.0` (CVE-2016-2224, CVE-2021-43523, CVE-2022-30295)
- **Media (USB, off by default)**: minidlna 1.2.1 → 1.3.3 with ASUS changes carried forward and parser fixes, libexif 0.6.26, flac 1.4.3, libid3tag Debian patches, ffmpeg backports
- **Other packages**: sqlite 3.54.1 (no FTS/R-Tree), dnsmasq upstream master `6aee2a4`, ncurses 6.6, socat 1.8.1.3, e2fsprogs, zlib, libusb, iptables, json-c, lz4, lzo, jansson, libffi, pppd/rp-pppoe, samba (nmbd/smbd bounds, winreg SaveKey/RestoreKey off)

Tested: NG18 trial 1 h 5 min clean; NG20 1 h 50 min clean on its trial, then made permanent (6 h capture continuing). All three: full build, loader check against the previous image, 8/8 QEMU tests.

CI: kernel CVE records classified by the files their fixes touch (`scripts/kernel-files.py`, `data/kernel-cve-files.json`): of 3122 records for 3.10.104, 1939 touch nothing built and 413 files 3.10 doesn't have; 692 open after the NG20 waivers.

## [ng17-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng17-r5.2.9) — 2026-12-06 — NG17 (`bluecave-ng17` @ `f9bc5b4a9`; includes NG15 and NG16)

Security:
- **expat 2.0.1 → 2.11.0** (avahi and dbus; 67 → 5 known CVEs), small uClibc port (`482723125`, `c8cc6ffd8`, `7ef53c6df`)
- **curl 8.17.0 → 8.23.0** (61 CVEs fixed upstream; none reachable from the NG update check or ad-blocker) (`3a42422bc`)
- **busybox**: DHCP client packet length (WAN), FAT/HFS+/NTFS label probing of USB disks, passwd/group parsing (`34dc57c33`, `ae08640bc`, `e6f51e300`)
- **libevent**: five upstream CVE fixes (`5cb0a15d8`)
- **lldpd**: VLAN decapsulation over-read, reachable from the LAN on every node (`e6169a92c`)
- **samba 3.6**: SMB2 IOCTL reply size capped (`6eaea28b5`)
- **Router's own DNS lookups go through dnsmasq** after the clock is set (random query IDs and ports instead of uClibc's predictable ones); router mode, `ng_local_resolver=0` turns it off (`47ea876c0`)
- **Media server (DLNA) off by default; Time Machine (netatalk 3.0.5) no longer built** (`b1f6a2351`, `868ba0014`). Existing installs keep their media-server setting

Fixes:
- **avahi (mDNS) could stay stopped after boot** since NG16 removed AiCloud (whose WebDAV start used to bring it back); the watchdog now restarts it (`bf0538cc6`)

Size: toolchain libraries stripped (5.1 → 1.5 MB on disk) (`ac8bc1e07`)

CI: CVE report with Debian version matching, de-duplication and evidence-based waivers (545 open instead of 872); see [docs/CVE-WAIVERS.md](docs/CVE-WAIVERS.md)

## NG16 (`bluecave-ng16` @ `c5af710d0`; released in ng17-r5.2.9)

- **SSH**: legacy algorithms pinned off in dropbear's build config, AES-GCM on, password-login switch can't lock you out when no key is set, optional idle timeout `sshd_idle_timeout` (`086dab615`)
- **Kernel/network hardening** at boot (kptr/dmesg restrict, symlink/hardlink protection, no ICMP redirects or source routing, SYN cookies also on nodes); `nvram set ng_harden=0` turns it off (`7e84609e0`)
- **Softcenter removed** (SWRT app store; the source of NG13's login bypass) and **AiCloud removed** (lighttpd, WebDAV, Smart Sync): image 2.7 MB smaller, 275 files fewer (`7f9280ccf`, `5c2840305`)
- **Samba page**: SMB protocol (SMB1+SMB2 / SMB2 only / SMB1 only), NTLMv1 switch, master browser and WINS options (`d7d0765ba`)
- **Tools → Traffic** (router mode): per-device traffic counts that include hardware-accelerated flows, today / month / history (`235869585`)
- **WPA3** (opt-in, separate build flag `NG_WPA3=y`, off in normal builds): WPA2/WPA3 mixed or WPA3-only on the main 2.4/5 GHz networks, with hostapd's Dragonblood fixes backported (`f3eb2e8b3`)
- Not in NG16: netatalk (Time Machine) and minidlna (media server) security fixes; the work was stopped by the model's safeguards and remains to be done

## NG15 (`bluecave-ng15` @ `4158fb8b0`; released in ng17-r5.2.9)

Features:
- **Settings backup and restore** (Administration → Restore/Save/Upload Setting): scheduled or on-demand nvram + JFFS backups to `/jffs/backups` or a USB disk, newest 5 kept, files 0600; restore checks the model and refuses archives that write outside `/jffs`. Off by default; works on AiMesh nodes (`81f819890`)
- **Tools → Health**: 48 h history every 5 min of CPU and radio temperatures, load, memory, wired uplink, backhaul state and signal, Wi-Fi clients; charts, reboot markers, CSV download; optional daily copy on `/jffs`. Works on AiMesh nodes (`596683d7f`)
- **DNS ad-blocking** (LAN → Ad-blocking, router mode): blocklists (OISD, StevenBlack, AdGuard or custom) over verified HTTPS, strict domain checks, allowlist, daily update, `/jffs` copy for boot; about 46 bytes of RAM per blocked domain (`0cc42057e`)
- **WireGuard client**: port forwards to tunneled devices now work (connection marks), IPv6 from tunneled devices is blocked by default or routed through the tunnel when it carries IPv6 (`68a32765d`)
- **Signed releases**: the update check verifies a newer release's signature once a release key exists; `scripts/verify-release.sh` and `trial-boot.sh` verify before flashing (`147cee505`; key setup in [docs/SIGNING.md](docs/SIGNING.md))

Security:
- **samba 3.0.33 → 3.6.25** (Merlin's patched tree) with backports for CVE-2017-2619 (symlink race), CVE-2016-2123/2125 and CVE-2022-32742; SMB2 support; NTLMv1 and LANMAN off by default (`15c9cfcf4`..`2a8ba103d`)
- **Fixed: root command injection through samba account names and passwords**: smbpasswd was called through a shell; now called directly, in both samba builds (`2a8ba103d`)

## [ng14-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng14-r5.2.9) — 2026-12-06 — NG14 (`bluecave-ng14` @ `bab09de62`; includes NG13)

Fewer open ports on an AiMesh node:
- Lantiq's Wi-Fi log server (tcp 2008, no login) only starts with `wave_logserver=1` (`e733b7fdd`)
- wanduck's redirect servers (tcp 18017, udp 18018) are not opened in AP/node mode, where nothing redirects to them (`e1f76736a`)
- infosvr (udp 9999) is not started on an AiMesh node (`infosvr_node=1` to keep it); ASUS's "find device" tools no longer list the node (`2acb11414`)

Features:
- **WireGuard client** (VPN → WireGuard Client, router mode): import a provider `.conf`, whole LAN or listed devices through the tunnel, kill switch, tunnel DNS, live status. IPv4 only (`ecffdb6db`)
- **SSH brute-force protection** (Administration → System, off by default): a 4th new SSH connection from one address within 60 s is dropped; router mode and AiMesh nodes (`fcfbbbf81`)
- **System Log**: remote syslog port and log levels on the page, firmware messages logged at notice instead of emergency (`9d92959e1`)

Security updates for USB / AiCloud packages:
- **pcre 8.31 → 8.45** (`be330aa0d`), **libxml2 2.7.7 → 2.13.9** (same `libxml2.so.2`; billion-laughs and XXE blocked) (`518852e57`)
- **lighttpd 1.4.39** (AiCloud): CVE-2018-19052 path traversal, output escaping, header use-after-free and webdav fixes backported; the prebuilt AiCloud modules still load (`1984fcd32`)
- **samba 3.0.33**: SMB1 write length checks (CVE-2017-12163, CVE-2022-32742). Badlock and the symlink race remain; they need the 3.6 switch (`bab09de62`)

Fixes:
- WireGuard server: its masquerade rule was lost when the nat table was restored (NG8 bug) (`769f3cb5f`)

## NG13 (`bluecave-ng13` @ `f806bd12d`; released in ng14-r5.2.9)

Security fixes for ASUS's own services (from an audit of what listens on an AiMesh node):
- **httpd: login bypass closed** (router mode; on a node the AiMesh check already blocked it). Details after release (`e3b57c00d`)
- httpd: the VPN upload handler only sets its own two settings (`4b463ba27`)
- infosvr: factory command feature compiled out, its buffer bounded (`b476a18e5`)
- Format-string fixes across httpd, rc, shared and infosvr (11 files) (`64a23fd3b`)
- IFTTT token page requires login; the token is never left empty. **IFTTT/Alexa account linking no longer works** (`1c9771a51`)
- QoS: bandwidth limits and MACs validated before they reach the generated scripts (`d2cc046d3`)
- **Printer servers (lpd, u2ec) off by default**; turn them on under USB → Printer Server (`4c3540e5c`)
- wanduck: string handling bounded (`fe4112e80`)

Features:
- **LED off / night schedule** (Tools → Other Settings): ring and status light off always or during a daily window; survives reboots; not undone by the main router's brightness sync (`06fc98a0f`)
- **NTP server for the LAN** (Administration → System, router mode), with optional redirect of LAN NTP to the router and DHCP option 42 (`e043a864b`)
- **Custom DHCP options** (LAN → DHCP Server, router mode), strictly validated, bad lines skipped (`8fe131638`)
- **DNS-over-TLS** (WAN page, router mode): stubby 0.4.3 / getdns 1.7.3 / libyaml 0.2.5 on OpenSSL 3.5, strict or opportunistic, presets for Cloudflare, Google, Quad9, CleanBrowsing, AdGuard, Mullvad (`9cc2f49d7`..`f806bd12d`)
- Release workflow: 8th QEMU test (stubby, real DoT queries)

## [ng12-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng12-r5.2.9) — 2026-12-06 — NG12 (`bluecave-ng12` @ `68fc8111ff`)

- **Firmware Upgrade page** on NG: when *Check* finds a newer Blue Cave NG release, the page shows its tag with a link to the release instead of ASUS's "New Firmware Available" dialog, whose Upgrade button could only fail (web upgrades are refused since NG10). The tag is validated before it goes into the page (`a7bf7c007`)

## [ng11-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng11-r5.2.9) — 2026-12-06 — NG11 (`bluecave-ng11` @ `85479fabe3`)

- **QR code** for each WireGuard client config on the WireGuard page, for the phone apps' "Create from QR code". Library: qrcode-generator 2.0.4 (MIT, unmodified, integrity-checked npm tarball) as `www/js/qrcode.js` (`85479fabe3`)

## [ng10-r5.2.9](https://github.com/mbshin/bluecave-ng/releases/tag/ng10-r5.2.9) — 2026-12-05 — NG10 (`bluecave-ng10` @ `a9eacb4509`; includes NG9)

- **Safe firmware update check**: "Check for update" asks this project's GitHub releases (verified TLS, no model name sent) instead of SWRT's `update.paldier.com` (model name posted, certificate checks off). A newer release is announced with a link; nothing is downloaded (`a9eacb4509`)
- **Web UI / AiMesh firmware upgrade disabled on NG**: `webs_upgrade.sh` refuses, so neither the Update button nor an AiMesh "update all nodes" can replace NG with SWRT or ASUS firmware (`a9eacb4509`)

### NG9 (`bluecave-ng9`, released in ng10)

- **WireGuard web page** (VPN → WireGuard): enable, tunnel address, port, server key; up to 16 clients with keys generated by the router, per-client config (all traffic or home network only) shown and downloadable as `.conf`. rc turns `wgs_clients` into peers; new nvram `wgs_dns`, `wgs_endpoint`, `wgs_clients`, runtime `wgs_state` (`f4659ee9a`)
- Fix: the `wireguard` rc_support flag depended on SmartDNS being enabled (`f4659ee9a`)
- Release workflow runs the 7 QEMU smoke tests before creating the draft and attaches `qemu-smoke.txt`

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
