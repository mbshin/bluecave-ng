#!/usr/bin/env python3
"""Software bill of materials for a Blue Cave NG image.

    sbom.py IMAGE.trx [--src FIRMWARE_SRC] [-o sbom.json] [-t sbom.txt]
    sbom.py --rootfs DIR [--kernel-version V] ...

Lists the third-party packages in the image with their versions, found from
version strings in the extracted rootfs (`BusyBox v1.25.1`, `OpenSSL 3.5.9`,
`dnsmasq` `2.93`, ...), the kernel banner and library file names. With --src
(the firmware source checkout), a package whose binary has no version string
takes the version from its `release/src/router/<pkg>-<version>` directory.
Packages that are only prebuilt ASUS/Lantiq blobs are not listed.

Writes CycloneDX 1.5 JSON (-o) and a readable table (-t, or stdout).
Python 3 standard library only, plus `unsquashfs` for a .trx.
"""

import argparse
import datetime
import glob
import json
import os
import re
import sys
import tempfile
import uuid

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgdiff  # noqa: E402  (split_trx, unsquash)

V = rb"(\d+\.\d+(?:\.\d+)*[a-z]?)"

# name, cpe "vendor:product" (for reference), rootfs files (globs), version regexes,
# source directory prefix under release/src/router
PACKAGES = [
    ("busybox", "busybox:busybox", ["bin/busybox"], [rb"BusyBox v" + V, rb"busybox " + V], "busybox"),
    ("dnsmasq", "thekelleys:dnsmasq", ["usr/sbin/dnsmasq"], [rb"\x00(2\.\d\d)\x00"], "dnsmasq"),
    ("curl", "haxx:libcurl", ["usr/lib/libcurl.so.4*", "usr/sbin/curl", "usr/bin/curl"],
     [rb"libcurl/" + V, rb"\x00(\d+\.\d+\.\d+)(?:-DEV)?\x00"], "curl"),
    ("dropbear", "dropbear_ssh_project:dropbear_ssh", ["usr/sbin/dropbear", "usr/bin/dropbearmulti"],
     [rb"\x00(20\d\d\.\d+)\x00"], "dropbear"),
    ("openssl", "openssl:openssl", ["usr/lib/libcrypto.so.3"], [rb"OpenSSL (3\.\d+\.\d+[a-z]?)"], "openssl-3"),
    ("lighttpd", "lighttpd:lighttpd", ["usr/sbin/lighttpd"], [rb"lighttpd/" + V], "lighttpd"),
    ("samba", "samba:samba", ["usr/sbin/smbd", "usr/sbin/smbd*"],
     [rb"\x00(3\.\d+\.\d+)\x00", rb"Version (3\.\d+\.\d+)"], "samba"),
    ("pcre", "pcre:pcre", ["usr/lib/libpcre.so*"], [rb"\x00(8\.\d\d) 20\d\d-\d\d-\d\d"], "pcre"),
    ("libxml2", "xmlsoft:libxml2", ["usr/lib/libxml2.so*"], [rb"\x00(2\d{4})\x00"], "libxml2"),
    ("zlib", "zlib:zlib", ["usr/lib/libz.so*", "lib/libz.so*"], [rb"inflate " + V], "zlib"),
    ("sqlite", "sqlite:sqlite", ["usr/lib/libsqlite3.so*"], [rb"[\x00\x01](3\.\d+\.\d+)\x00"], "sqlite"),
    ("openvpn", "openvpn:openvpn", ["usr/sbin/openvpn"], [rb"\x00(2\.\d+\.\d+)\x00"], "openvpn"),
    ("miniupnpd", "miniupnp_project:miniupnpd", ["usr/sbin/miniupnpd"], [rb"miniupnpd " + V], "miniupnpd"),
    ("avahi", "avahi:avahi", ["usr/sbin/avahi-daemon"], [rb"%s (0\.\d+(?:\.\d+)?) starting"], "avahi"),
    ("lldpd", "lldpd_project:lldpd", ["usr/sbin/lldpd"], [rb"lldpd " + V], "lldpd"),
    ("hostapd", "w1.fi:hostapd", ["bin/hostapd", "usr/sbin/hostapd"], [rb"hostapd v" + V], "hostapd"),
    ("wpa_supplicant", "w1.fi:wpa_supplicant", ["bin/wpa_supplicant", "usr/sbin/wpa_supplicant"],
     [rb"wpa_supplicant v" + V], "hostapd"),
    ("stubby", "getdnsapi:stubby", ["usr/sbin/stubby"], [rb"Stubby " + V], "stubby"),
    ("getdns", "getdnsapi:getdns", ["usr/sbin/stubby", "usr/lib/libgetdns.so*"], [rb"getdns " + V], "getdns"),
    ("wireguard-tools", "wireguard:wireguard-tools", ["usr/sbin/wg", "usr/bin/wg"], [rb"\x00(1\.0\.\d{8})\x00"],
     "wireguard-tools"),
    ("socat", "dest-unreach:socat", ["usr/sbin/socat", "usr/bin/socat"], [rb"socat version " + V, rb"\x00(1\.\d\.\d\.\d)\x00"],
     "socat"),
    ("libgcrypt", "gnupg:libgcrypt", ["usr/lib/libgcrypt.so*"], [rb"\x00(1\.\d+\.\d+)\x00"], "libgcrypt"),
    ("libgpg-error", "gnupg:libgpg-error", ["usr/lib/libgpg-error.so*"], [], "libgpg-error"),
    ("gdbm", "gnu:gdbm", ["usr/lib/libgdbm.so*"], [rb"GDBM version " + V], "gdbm"),
    ("libical", "libical_project:libical", ["usr/lib/libical.so*"], [], "libical"),
    ("expat", "libexpat_project:libexpat", ["usr/lib/libexpat.so*"], [rb"expat_" + V], "expat"),
    ("glib", "gnome:glib", ["usr/lib/libglib-2.0.so*"], [], "glib"),
    ("dbus", "freedesktop:dbus", ["usr/lib/libdbus-1.so*"], [rb"libdbus " + V], "dbus"),
    ("libevent", "libevent_project:libevent", ["usr/lib/libevent-2*.so*", "usr/lib/libevent*.so*"],
     [rb"(2\.\d+\.\d+)-stable"], "libevent"),
    ("iptables", "netfilter:iptables", ["usr/sbin/xtables-multi", "usr/sbin/iptables", "usr/lib/libxtables.so*"],
     [rb"iptables v?" + V, rb"\x00(1\.4\.\d+)\x00"], "iptables"),
    ("iproute2", "iproute2_project:iproute2", ["usr/sbin/ip", "sbin/ip"], [rb"iproute2-ss(\d+)"], "iproute2"),
    ("ppp", "samba:ppp", ["usr/sbin/pppd"], [rb"pppd version " + V, rb"\x00(2\.4\.\d+)\x00"], "ppp"),
    ("ncurses", "gnu:ncurses", ["usr/lib/libncurses.so.6*", "usr/lib/libncurses.so*"], [rb"ncurses " + V], "ncurses"),
    ("libusb", "libusb:libusb", ["usr/lib/libusb-1.0.so*"], [], "libusb10"),
    ("libusb-compat", "libusb:libusb-compat", ["usr/lib/libusb-0.1.so*"], [], "libusb"),
    ("bluez", "bluez:bluez", ["usr/bin/bluetoothd", "usr/sbin/bluetoothd"], [rb"\x00(5\.\d+)\x00"], "bluez"),
    ("e2fsprogs", "e2fsprogs_project:e2fsprogs", ["usr/lib/libext2fs.so*", "usr/sbin/mke2fs", "usr/sbin/e2fsck"],
     [rb"\x00(1\.4\d\.\d+)\x00"], "e2fsprogs"),
    ("netatalk", "netatalk:netatalk", ["usr/sbin/afpd"], [rb"\x00(3\.\d+\.\d+)\x00"], "netatalk"),
    ("minidlna", "readymedia_project:readymedia", ["usr/sbin/minidlna"], [rb"MiniDLNA/" + V, rb"minidlna " + V],
     "minidlna"),
    ("json-c", "json-c:json-c", ["usr/lib/libjson-c.so*"], [rb"\x00 ?(0\.\d+(?:\.\d+)?)\x00"], "json-c"),
    ("jansson", "jansson_project:jansson", ["usr/lib/libjansson.so*"], [], "jansson"),
    ("libnl", "libnl_project:libnl", ["usr/lib/libnl-3.so*"], [], "libnl"),
    ("lz4", "lz4_project:lz4", ["usr/lib/liblz4.so*"], [], "lz4"),
    ("lzo", "oberhumer:lzo", ["usr/lib/liblzo2.so*"], [], "lzo"),
    ("libev", "libev_project:libev", ["usr/lib/libev.so*"], [], "libev"),
    ("libffi", "libffi_project:libffi", ["usr/lib/libffi.so*"], [], "libffi"),
    ("libiconv", "gnu:libiconv", ["usr/lib/libiconv.so*"], [], "libiconv"),
    ("readline", "gnu:readline", ["usr/lib/libreadline.so*"], [], "readline"),
    ("db", "oracle:berkeley_db", ["usr/lib/libdb-*.so"], [rb"Berkeley DB " + V], "db-"),
    ("libcap-ng", "libcap-ng_project:libcap-ng", ["usr/lib/libcap-ng.so*"], [], "libcap-ng"),
    ("ffmpeg", "ffmpeg:ffmpeg", ["usr/lib/libavcodec.so*"], [rb"FFmpeg version " + V, rb"Lavc(\d+\.\d+\.\d+)"],
     "ffmpeg"),
    ("libexif", "libexif_project:libexif", ["usr/lib/libexif.so*"], [], "libexif"),
    ("libjpeg", "ijg:libjpeg", ["usr/lib/libjpeg.so*"], [], "jpeg"),
    ("flac", "flac_project:flac", ["usr/lib/libFLAC.so*"], [rb"reference libFLAC " + V], "flac"),
    ("libid3tag", "underbit:libid3tag", ["usr/lib/libid3tag.so*"], [rb"ID3 Tag Library " + V], "libid3tag"),
    ("neon", "webdav:neon", ["usr/lib/libneon.so*"], [rb"neon " + V], "neon"),
    ("mbedtls", "arm:mbed_tls", ["usr/lib/libmbedcrypto.so*", "usr/lib/libmbedtls.so*"], [rb"mbed TLS " + V],
     "mbedtls"),
    ("ipset", "netfilter:ipset", ["usr/sbin/ipset", "usr/lib/libipset.so*"], [rb"ipset v?" + V], "ipset"),
    ("uclibc", "uclibc:uclibc", ["lib/librt-*.so", "lib/libuClibc-*.so"], [], None),
]

# version from a library file name: libfoo.so.1.2.3 is the soname, not the
# package version, except for these (file pattern -> version transform)
SONAME_VERSION = {
    "glib": (r"libglib-2\.0\.so\.0\.(\d+)(\d\d)\.(\d+)$", lambda m: "2.%d.%d" % (int(m.group(1)), int(m.group(2)))),
    "uclibc": (r"lib(?:rt|uClibc)-(\d+\.\d+\.\d+(?:\.\d+)?)\.so$", lambda m: m.group(1)),
    "lz4": (r"liblz4\.so\.(\d+\.\d+\.\d+)$", lambda m: m.group(1)),
    "readline": (r"libreadline\.so\.(\d+\.\d+)$", lambda m: m.group(1)),
    "libnl": (r"libnl-3\.so\.200\.(\d+)\.0$", lambda m: "3.2.%s" % m.group(1)),
}


def read(path, limit=64 << 20):
    if not path:
        return b""
    try:
        with open(path, "rb") as f:
            return f.read(limit)
    except OSError:
        return b""


def in_root(root, path, depth=0):
    """`path` (inside the extracted rootfs) with symlinks resolved inside
    `root`: an absolute link target is taken relative to the image, not the
    host. None for a dangling link or a loop."""
    root = os.path.abspath(root)
    rel = os.path.relpath(os.path.abspath(path), root).split(os.sep)
    cur = root
    for i, part in enumerate(rel):
        if part in ("", "."):
            continue
        if part == "..":
            cur = os.path.dirname(cur) if cur != root else root
            continue
        nxt = os.path.join(cur, part)
        if os.path.islink(nxt):
            if depth > 40:
                return None
            t = os.readlink(nxt)
            t = os.path.join(root, t.lstrip("/")) if t.startswith("/") else os.path.join(cur, t)
            nxt = in_root(root, os.path.join(t, *rel[i + 1:]) if rel[i + 1:] else t, depth + 1)
            return nxt
        cur = nxt
    return cur if os.path.lexists(cur) else None


def find_files(root, pattern):
    """Regular files (or symlinks to one inside the image) matching `pattern`.
    Dangling links, e.g. left behind by a removed package, don't count."""
    out = []
    for p in sorted(glob.glob(os.path.join(root, pattern))):
        real = in_root(root, p)
        if real and os.path.isfile(real) and not os.path.islink(real):
            out.append(p)
    return out


SRC_VERSION_RES = [
    ("configure", re.compile(r"^PACKAGE_VERSION='([^']+)'", re.M)),
    ("configure.ac", re.compile(r"AC_INIT\(\[?[\w.+-]+\]?,\s*\[?(\d[\w.]*)\]?")),
    ("jversion.h", re.compile(r'#define\s+JVERSION\s+"(\w+)')),
    ("Makefile", re.compile(r"^(?:PKG_)?VERSION\s*[:?]?=\s*(\d[\w.]*)\s*$", re.M)),
]


def src_version(src, prefix):
    """Version from release/src/router/<prefix>-<version>, or from the
    configure/configure.ac/Makefile of release/src/router/<prefix>.
    Returns (version, where) or (None, candidates)."""
    if not src or not prefix:
        return None, None
    base = os.path.join(src, "release/src/router")
    name = prefix.rstrip("-")
    found = {}
    for p in glob.glob(os.path.join(base, glob.escape(name) + "-*")):
        m = re.match(re.escape(name) + r"-(\d+(?:\.\d+)+[a-z]?)$", os.path.basename(p))
        if m and os.path.isdir(p):
            found.setdefault(m.group(1), os.path.relpath(p, src))
    if len(found) == 1:
        return next(iter(found.items()))
    if found:
        return None, "; ".join(sorted(found.values()))
    d = os.path.join(base, name)
    for fn, rx in SRC_VERSION_RES:
        m = rx.search(read(os.path.join(d, fn)).decode("utf-8", "replace"))
        if m:
            return m.group(1), os.path.relpath(os.path.join(d, fn), src)
    return None, None


def detect(root, src):
    comps = []
    for name, cpe, files, regexes, srcdir in PACKAGES:
        paths = []
        for pat in files:
            paths += [p for p in find_files(root, pat) if p not in paths]
        if not paths:
            continue
        version = evidence = None
        others = []  # (version, evidence) of further copies with another version
        for p in paths:
            data = read(in_root(root, p))
            # once a version is known, only the first (most specific) regex
            # looks for another copy of the package in a different version,
            # e.g. a second, older wpa_supplicant for WAN 802.1X
            for rx in regexes[:1] if version else regexes:
                m = re.search(rx, data)
                if m:
                    v = m.group(1).decode("ascii")
                    if name == "libxml2":  # LIBXML_VERSION_STRING "21309"
                        v = "%d.%d.%d" % (int(v[0]), int(v[1:3]), int(v[3:]))
                    ev = "string %r in /%s" % (m.group(0).strip(b"\0").decode("ascii", "replace")[:60],
                                               os.path.relpath(p, root))
                    if not version:
                        version, evidence = v, ev
                    elif v != version and v not in [o[0] for o in others]:
                        others.append((v, ev))
                    break
        if not version and name in SONAME_VERSION:
            rx, fn = SONAME_VERSION[name]
            for p in paths:
                m = re.search(rx, os.path.basename(p))
                if m:
                    version, evidence = fn(m), "file name /%s" % os.path.relpath(p, root)
                    break
        if not version:
            v, where = src_version(src, srcdir)
            if v:
                version, evidence = v, "source directory %s (present in image: /%s)" % (where, os.path.relpath(paths[0], root))
            else:
                evidence = "present in image (/%s), version not found%s" % (
                    os.path.relpath(paths[0], root), "; candidates: " + where if where else "")
        comps.append({"name": name, "version": version, "cpe": cpe, "evidence": evidence})
        for v, ev in others:
            comps.append({"name": name, "version": v, "cpe": cpe, "evidence": ev + " (second copy)"})
    return comps


def kernel_version(parts):
    for k, v in parts.items():
        if k.startswith("kernel"):
            m = re.search(rb"Linux version (\d+\.\d+\.\d+)", v)
            if m:
                return m.group(1).decode()
    return None


def firmware_version(root, trx):
    if trx:
        m = re.search(r"BLUECAVE_(NG\d+_R[\d.]+_\d+-g[0-9a-f]+)", os.path.basename(trx))
        if m:
            return m.group(1)
    data = read(in_root(root, os.path.join(root, "usr/lib/libshared.so")))
    m = re.search(rb"BLUECAVE_(NG\d+_R[\d.]+-g[0-9a-f]+)", data)
    return m.group(1).decode() if m else "unknown"


def purl(c):
    return "pkg:generic/%s@%s" % (c["name"], c["version"]) if c["version"] else "pkg:generic/%s" % c["name"]


def cyclonedx(comps, fw):
    out = []
    for c in comps:
        e = {
            "type": "operating-system" if c["name"] == "linux" else "library",
            "bom-ref": "%s@%s" % (c["name"], c["version"] or "unknown"),
            "name": c["name"],
            "purl": purl(c),
            "properties": [{"name": "bluecave:evidence", "value": c["evidence"]}],
        }
        if c["version"]:
            e["version"] = c["version"]
            if c.get("cpe"):
                vendor, product = c["cpe"].split(":")
                e["cpe"] = "cpe:2.3:%s:%s:%s:%s:*:*:*:*:*:*:*" % ("o" if c["name"] == "linux" else "a", vendor, product, c["version"])
        out.append(e)
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": "urn:uuid:%s" % uuid.uuid4(),
        "version": 1,
        "metadata": {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tools": {"components": [{"type": "application", "name": "bluecave-ng scripts/sbom.py"}]},
            "component": {"type": "firmware", "bom-ref": "bluecave-ng", "name": "Blue Cave NG", "version": fw},
        },
        "components": out,
    }


def table(comps, fw):
    lines = ["SBOM: Blue Cave NG %s (%d packages)" % (fw, len(comps)), ""]
    lines.append("%-16s %-14s %s" % ("package", "version", "evidence"))
    for c in comps:
        lines.append("%-16s %-14s %s" % (c["name"], c["version"] or "?", c["evidence"]))
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="CycloneDX SBOM for a Blue Cave NG image.")
    ap.add_argument("trx", nargs="?", help="image (.trx); extracted with unsquashfs into a temp dir")
    ap.add_argument("--rootfs", help="already extracted rootfs instead of a .trx")
    ap.add_argument("--kernel-version", help="kernel version when using --rootfs (default: lib/modules)")
    ap.add_argument("--src", help="firmware source checkout (for versions of packages without a version string)")
    ap.add_argument("-o", "--output", help="CycloneDX JSON output file")
    ap.add_argument("-t", "--table", help="table output file (default: stdout)")
    args = ap.parse_args()
    if bool(args.trx) == bool(args.rootfs):
        ap.error("give a .trx or --rootfs")

    with tempfile.TemporaryDirectory(prefix="sbom.") as work:
        kver = args.kernel_version
        if args.trx:
            with open(args.trx, "rb") as f:
                parts = imgdiff.split_trx(f.read())
            kver = kver or kernel_version(parts)
            root, _ = imgdiff.unsquash(parts.pop("rootfs"), "rootfs", work)
        else:
            root = args.rootfs
        if not kver:
            mods = glob.glob(os.path.join(root, "lib/modules/*/"))
            kver = os.path.basename(mods[0].rstrip("/")) if mods else None
        comps = []
        if kver:
            comps.append({"name": "linux", "version": kver, "cpe": "linux:linux_kernel",
                          "evidence": "kernel banner" if args.trx else "lib/modules"})
        comps += detect(root, args.src)
        fw = firmware_version(root, args.trx)

    txt = table(comps, fw)
    if args.table:
        with open(args.table, "w") as f:
            f.write(txt)
    else:
        sys.stdout.write(txt)
    if args.output:
        with open(args.output, "w") as f:
            json.dump(cyclonedx(comps, fw), f, indent=1)
            f.write("\n")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as ex:
        print("sbom: %s" % ex, file=sys.stderr)
        sys.exit(2)
