#!/usr/bin/env python3
"""Known vulnerabilities for the packages in an SBOM, from OSV.dev.

    cvecheck.py sbom.json [-w docs/CVE-WAIVERS.md] [-o cve-report.txt]

Reads the CycloneDX file written by sbom.py and asks the OSV.dev API
(https://api.osv.dev/v1/querybatch, no key) which known vulnerabilities affect
each package version. Only package names and versions are sent.

OSV has no ecosystem for C packages built from upstream tarballs, so each
package is mapped (OSV_MAP below) to what OSV does cover:

  GIT     the upstream git repository and the release tag of our version;
          OSV resolves the tag and checks it against the affected commit
          ranges (from the CVE records). Precise when the repository is indexed.
  Debian  the Debian source package, our upstream version compared with
          Debian's versions (with Debian's epoch). Approximate: Debian's
          ranges start at 0, so CVEs in code added after our version are
          listed too, and fixes Debian backported count as later versions.
          Two corrections are applied locally to Debian-only findings:
          - "fixed per Debian": a Debian release fixed it in the first
            upload (-1) of an upstream version that is ours or older, so
            the fix is in that upstream release. OSV itself compares
            "2.93" < "2.93-1" and matches any Debian release that has no
            fix yet, so these were listed as open. Later revisions and
            security uploads (2.6-7, +deb12u1) are Debian patches and
            don't count.
          - Debian advisories (DSA/DLA/DTSA) repeat the per-CVE DEBIAN-CVE
            records of the same package and are folded, not counted.
  Linux   the kernel's own CNA records (thousands for 3.10). With
          --kernel-files (kernel-files.py: the source files compiled into the
          image) each record is matched by the files its fix touches
          (data/kernel-cve-files.json, from the kernel CNA's vulns.git):
          - "not built": none of its files is compiled (or, for a record
            that names only headers, included); waived automatically
          - "not present": none of its files exists in this kernel tree
            (added later, other architectures); waived automatically
          - the rest (built, or no file data) is listed as open.
          Without --kernel-files the records are only counted.

Packages without a mapping are reported as "not covered". CVEs listed in the
waiver file (backported fixes, not applicable) are reported as waived; rows
with status "needs-review" stay open and are marked as such. Kernel rule rows
(`files:PREFIX ...` in the CVE column) apply to every built kernel record whose
files all start with one of the prefixes.

Informational: exits 0 even when vulnerabilities are found or OSV can't be
reached (the report says so); 2 only for usage errors.
"""

import argparse
import concurrent.futures
import datetime
import fnmatch
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request

OSV = "https://api.osv.dev/v1"
UA = "bluecave-ng-cvecheck/1"
HERE = os.path.dirname(os.path.abspath(__file__))
KERNEL_MAP = os.path.join(HERE, "..", "data", "kernel-cve-files.json")

# package -> list of (ecosystem, name, version template). {v} is the version,
# {u} the version with dots as underscores.
OSV_MAP = {
    "linux": [("Linux", "Kernel", "{v}")],
    "openssl": [("GIT", "https://github.com/openssl/openssl", "openssl-{v}")],
    "curl": [("GIT", "https://github.com/curl/curl", "curl-{u}")],
    "dnsmasq": [("GIT", "git://thekelleys.org.uk/dnsmasq.git", "v{v}"), ("Debian", "dnsmasq", "{v}")],
    "lighttpd": [("GIT", "https://github.com/lighttpd/lighttpd1.4", "lighttpd-{v}"), ("Debian", "lighttpd", "{v}")],
    "samba": [("GIT", "https://github.com/samba-team/samba", "samba-{v}"), ("Debian", "samba", "2:{v}")],
    "libxml2": [("GIT", "https://gitlab.gnome.org/GNOME/libxml2", "v{v}")],
    "zlib": [("GIT", "https://github.com/madler/zlib", "v{v}")],
    "sqlite": [("GIT", "https://github.com/sqlite/sqlite", "version-{v}")],
    "miniupnpd": [("GIT", "https://github.com/miniupnp/miniupnp", "miniupnpd_{u}"), ("Debian", "miniupnpd", "{v}")],
    "avahi": [("GIT", "https://github.com/avahi/avahi", "v{v}"), ("Debian", "avahi", "{v}")],
    "lldpd": [("GIT", "https://github.com/lldpd/lldpd", "{v}"), ("Debian", "lldpd", "{v}")],
    "hostapd": [("GIT", "git://w1.fi/srv/git/hostap.git", "hostap_{u}"), ("Debian", "wpa", "2:{v}")],
    "wpa_supplicant": [("GIT", "git://w1.fi/srv/git/hostap.git", "hostap_{u}"), ("Debian", "wpa", "2:{v}")],
    "dropbear": [("GIT", "https://github.com/mkj/dropbear", "DROPBEAR_{v}"), ("Debian", "dropbear", "{v}")],
    "busybox": [("Debian", "busybox", "1:{v}")],
    "openvpn": [("Debian", "openvpn", "{v}")],
    "pcre": [("Debian", "pcre3", "2:{v}")],
    "expat": [("GIT", "https://github.com/libexpat/libexpat", "R_{u}")],
    "libgcrypt": [("GIT", "https://github.com/gpg/libgcrypt", "libgcrypt-{v}"), ("Debian", "libgcrypt20", "{v}")],
    "ppp": [("GIT", "https://github.com/ppp-project/ppp", "ppp-{v}"), ("Debian", "ppp", "{v}")],
    "jansson": [("GIT", "https://github.com/akheron/jansson", "v{v}")],
    "lz4": [("GIT", "https://github.com/lz4/lz4", "v{v}")],
    "libffi": [("GIT", "https://github.com/libffi/libffi", "v{v}")],
    "ffmpeg": [("GIT", "https://git.ffmpeg.org/ffmpeg.git", "n{v}")],
    "libexif": [("GIT", "https://github.com/libexif/libexif", "libexif-{u}-release")],
    "flac": [("GIT", "https://github.com/xiph/flac", "{v}")],
    "mbedtls": [("GIT", "https://github.com/Mbed-TLS/mbedtls", "mbedtls-{v}")],
    "libusb": [("GIT", "https://github.com/libusb/libusb", "v{v}")],
    "libical": [("GIT", "https://github.com/libical/libical", "v{v}")],
    "bluez": [("GIT", "https://github.com/bluez/bluez", "{v}"), ("Debian", "bluez", "{v}")],
    "glib": [("Debian", "glib2.0", "{v}")],
    "dbus": [("Debian", "dbus", "{v}")],
    "libevent": [("Debian", "libevent", "{v}")],
    "e2fsprogs": [("Debian", "e2fsprogs", "{v}")],
    "netatalk": [("Debian", "netatalk", "{v}")],
    "json-c": [("Debian", "json-c", "{v}")],
    "iptables": [("Debian", "iptables", "{v}")],
    "minidlna": [("Debian", "minidlna", "{v}")],
    "libnl": [("Debian", "libnl3", "{v}")],
    "socat": [("Debian", "socat", "{v}")],
    "ncurses": [("Debian", "ncurses", "{v}")],
    "neon": [("Debian", "neon27", "{v}")],
    "lzo": [("Debian", "lzo2", "{v}")],
    "uclibc": [("Debian", "uclibc", "{v}")],
    "libid3tag": [("Debian", "libid3tag", "{v}")],
}


# ---------------------------------------------------------------- CVSS

CVSS3_W = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}, "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62}, "C": {"H": 0.56, "L": 0.22, "N": 0}, "I": {"H": 0.56, "L": 0.22, "N": 0},
    "A": {"H": 0.56, "L": 0.22, "N": 0},
}


def roundup(x):
    i = int(round(x * 100000))
    return i / 100000.0 if i % 10000 == 0 else (math.floor(i / 10000) + 1) / 10.0


def cvss3(vector):
    """Base score of a CVSS:3.x vector, or None."""
    try:
        m = dict(p.split(":", 1) for p in vector.split("/")[1:])
        changed = m["S"] == "C"
        pr = {"N": 0.85, "L": 0.68 if changed else 0.62, "H": 0.5 if changed else 0.27}[m["PR"]]
        iss = 1 - (1 - CVSS3_W["C"][m["C"]]) * (1 - CVSS3_W["I"][m["I"]]) * (1 - CVSS3_W["A"][m["A"]])
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if changed else 6.42 * iss
        expl = 8.22 * CVSS3_W["AV"][m["AV"]] * CVSS3_W["AC"][m["AC"]] * pr * CVSS3_W["UI"][m["UI"]]
        if impact <= 0:
            return 0.0
        return roundup(min(1.08 * (impact + expl), 10)) if changed else roundup(min(impact + expl, 10))
    except (KeyError, ValueError, IndexError):
        return None


def score(v):
    best = None
    for s in v.get("severity", []) or []:
        if s.get("type") == "CVSS_V3" or str(s.get("score", "")).startswith("CVSS:3"):
            x = cvss3(s.get("score", ""))
            if x is not None and (best is None or x > best):
                best = x
    if best is None:
        sev = str((v.get("database_specific") or {}).get("severity", "")).upper()
        best = {"CRITICAL": 9.0, "HIGH": 7.0, "MODERATE": 5.0, "MEDIUM": 5.0, "LOW": 3.0}.get(sev)
    return best


# ---------------------------------------------------------------- OSV

def post(url, body, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def get(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def querybatch(queries, timeout, max_pages=20):
    """Returns a list of vuln-id lists, following next_page_token."""
    out = [[] for _ in queries]
    pending = list(range(len(queries)))
    tokens = {}
    for _ in range(max_pages):
        if not pending:
            break
        qs = []
        for i in pending:
            q = dict(queries[i])
            if i in tokens:
                q["page_token"] = tokens[i]
            qs.append(q)
        res = []
        for k in range(0, len(qs), 100):
            res += post(OSV + "/querybatch", {"queries": qs[k:k + 100]}, timeout)["results"]
        nxt = []
        for i, r in zip(pending, res):
            out[i] += [v["id"] for v in r.get("vulns", [])]
            if r.get("next_page_token"):
                tokens[i] = r["next_page_token"]
                nxt.append(i)
        pending = nxt
    return out


DEBIAN_ADVISORY = re.compile(r"^(DSA|DLA|DTSA)-")


def _dpkg_order(c):
    if c == "":
        return 0
    if c == "~":
        return -1
    if c.isalpha():
        return ord(c)
    return ord(c) + 256


def dpkg_cmp_part(a, b):
    """dpkg's verrevcmp for an upstream version or revision string."""
    i = j = 0
    while i < len(a) or j < len(b):
        while (i < len(a) and not a[i].isdigit()) or (j < len(b) and not b[j].isdigit()):
            ac = _dpkg_order(a[i] if i < len(a) and not a[i].isdigit() else "")
            bc = _dpkg_order(b[j] if j < len(b) and not b[j].isdigit() else "")
            if ac != bc:
                return -1 if ac < bc else 1
            i += 1
            j += 1
        while i < len(a) and a[i] == "0":
            i += 1
        while j < len(b) and b[j] == "0":
            j += 1
        first_diff = 0
        while i < len(a) and j < len(b) and a[i].isdigit() and b[j].isdigit():
            if not first_diff:
                first_diff = (a[i] > b[j]) - (a[i] < b[j])
            i += 1
            j += 1
        if i < len(a) and a[i].isdigit():
            return 1
        if j < len(b) and b[j].isdigit():
            return -1
        if first_diff:
            return first_diff
    return 0


def split_debian(v):
    """'2:4.1.17+dfsg-2+deb8u1' -> (2, '4.1.17+dfsg', '2+deb8u1')."""
    epoch = 0
    m = re.match(r"(\d+):(.*)$", v)
    if m:
        epoch, v = int(m.group(1)), m.group(2)
    up, _, rev = v.rpartition("-")
    if not up:
        up, rev = rev, ""
    return epoch, up, rev


def debian_fixed(v, debian_pkg, version):
    """The Debian version that shows `version` (our upstream version) has the
    fix for Debian record `v`, or None. Only the first upload (-1) of a new
    upstream version counts, and only when that version is ours or older:
    such an upload shows the fix is in that upstream release. A later
    revision (2.4-1.1, 2.6-7, +debNuM, ~bpo) is a Debian patch on an old
    version and says nothing about later upstream releases (Debian's KRACK
    fix was 2.4-1.1, upstream only fixed it in 2.7)."""
    for a in (v or {}).get("affected", []) or []:
        pkg = a.get("package") or {}
        if not str(pkg.get("ecosystem", "")).startswith("Debian") or pkg.get("name") != debian_pkg:
            continue
        for r in a.get("ranges", []) or []:
            for e in r.get("events", []) or []:
                fixed = e.get("fixed")
                if not fixed:
                    continue
                _, up, rev = split_debian(fixed)
                if rev not in ("1", "0.1"):
                    continue
                up = re.sub(r"[+~](dfsg|ds|repack)\d*$", "", up)
                if dpkg_cmp_part(version, up) >= 0:
                    return fixed
    return None


def debian_epochs(vulns, debian_pkg):
    """Epochs used by the fixed versions of `debian_pkg` in these records."""
    out = set()
    for v in vulns:
        for a in v.get("affected", []) or []:
            pkg = a.get("package") or {}
            if str(pkg.get("ecosystem", "")).startswith("Debian") and pkg.get("name") == debian_pkg:
                for r in a.get("ranges", []) or []:
                    for e in r.get("events", []) or []:
                        if e.get("fixed"):
                            out.add(split_debian(e["fixed"])[0])
    return out


def cve_of(vid, v=None):
    """The CVE id for an OSV id (DEBIAN-CVE-2020-1234 -> CVE-2020-1234)."""
    m = re.search(r"CVE-\d{4}-\d+", vid)
    if m:
        return m.group(0)
    for a in (v or {}).get("aliases", []) or []:
        if a.startswith("CVE-"):
            return a
    return vid


# ---------------------------------------------------------------- waivers

def load_waivers(path):
    """Markdown table rows `| package | CVE-... | status | note |` -> {(pkg, cve): (status, note)}.
    package: one or more SBOM names (`name` or `name@version`) or `*`; the
    id may also be an OSV id (OSV-2022-312) for records without a CVE."""
    w = {}
    if not path or not os.path.exists(path):
        return w
    with open(path, encoding="utf-8") as f:
        for line in f:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 3 and re.fullmatch(r"(CVE|OSV)-\d{4}-\d+", cells[1]):
                for pkg in re.split(r"[,\s]+", cells[0].strip("`")):
                    if pkg:
                        w[(pkg, cells[1])] = (cells[2], cells[3] if len(cells) > 3 else "")
    return w


def waived(w, pkg, cve, ver=None):
    """The waiver for `cve` in `pkg`: a row for `pkg@ver` (only that version
    of the package, when the image has two) wins over one for `pkg` or `*`."""
    return (ver and w.get(("%s@%s" % (pkg, ver), cve))) or w.get((pkg, cve)) or w.get(("*", cve))


def needs_review(wv):
    return bool(wv) and wv[0].lower().replace(" ", "-").startswith("needs-review")


def debian_name(name):
    return next((pkg for eco, pkg, _ in OSV_MAP.get(name, []) if eco == "Debian"), None)


def evaluate(found, details, waivers):
    """Classify the findings of each package.

    found: {(name, ver): {key: {"sources": set, "ids": set}}}, key = CVE id
    (or the OSV id when it has no CVE); details: {osv_id: record}.
    Returns (open_rows, waived_rows, per_pkg, debian_fixed_rows, folded);
    rows are (score, key, name, ver, sources, summary[, extra])."""
    open_rows, waived_rows, per_pkg, fixed_rows = [], [], [], []
    folded = 0
    for (name, ver), d in found.items():
        n_open = n_waived = 0
        top = None
        deb = debian_name(name)
        for cve, e in d.items():
            if name != "linux" and all(DEBIAN_ADVISORY.match(i) for i in e["ids"]):
                folded += 1
                continue
            vs = [details[i] for i in e["ids"] if i in details]
            sc = max([s for s in map(score, vs) if s is not None], default=None)
            summ = next((v.get("summary") or v.get("details", "") for v in vs if v.get("summary") or v.get("details")), "")
            summ = " ".join(summ.split())[:110]
            row = (sc, cve, name, ver, "+".join(sorted(e["sources"])), summ)
            if name != "linux" and deb and ver and e["sources"] == {"Debian"}:
                fx = next(filter(None, (debian_fixed(details.get(i), deb, ver) for i in sorted(e["ids"]))), None)
                if fx:
                    fixed_rows.append(row + (fx,))
                    continue
            wv = waived(waivers, name, cve, ver)
            if wv and not needs_review(wv):
                n_waived += 1
                waived_rows.append(row + (wv,))
            else:
                n_open += 1
                if name != "linux":
                    if wv:
                        row = row[:5] + ("[needs review: %s] %s" % (wv[1][:60], row[5]),)
                    open_rows.append(row)
                    if sc is not None and (top is None or sc > top):
                        top = sc
        per_pkg.append((name, ver, n_open, n_waived, top))
    return open_rows, waived_rows, per_pkg, fixed_rows, folded


# ---------------------------------------------------------------- kernel

KSRC = (".c", ".S", ".s")
KAUTO = ("not-built", "not-present")


def load_kernel_map(path):
    """kernel-cvemap.py output -> ({cve: [paths]}, meta)."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    paths = d["paths"]
    cves = {c: [paths[i] for i in ix] for c, ix in d["cves"].items()}
    return cves, {k: v for k, v in d.items() if k not in ("paths", "cves")}


def load_kernel_files(path):
    """kernel-files.py output -> {"kernel", "built", "headers", "present" (None if not recorded), ...}."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if not d.get("built"):
        raise ValueError("%s: no built files" % path)
    aliases = d.get("aliases") or {}
    dirs = {""}
    for f in d["built"]:
        parts = f.split("/")[:-1]
        dirs |= {"/".join(parts[:i]) for i in range(1, len(parts) + 1)}
    return {"kernel": d.get("kernel"), "built": set(d["built"]), "headers": set(d.get("headers", [])),
            "built_dirs": dirs,
            "present": set(d["present"]) | set(aliases) if "present" in d else None,
            "aliases": aliases, "not_shipped": d.get("modules_not_shipped", [])}


def kernel_class(files, kf):
    """How a kernel record naming `files` relates to the image: "built" (a listed
    .c/.S file is compiled, or a listed header is included by one), "not-built",
    "not-present" (no listed file exists in the tree) or "unknown" (no files, or
    only Makefiles/Kconfig/dts in a directory with compiled code; in one without,
    e.g. arch/arm64/Kconfig, they are "not-built"). A file that exists only under an
    older name (kf["aliases"], from kernel-files.py) is checked under that name."""
    if not files:
        return "unknown"
    files = [kf.get("aliases", {}).get(f, f) for f in files]
    src = [f for f in files if f.endswith(KSRC)]
    hdr = [f for f in files if f.endswith(".h")]
    if any(f in kf["built"] for f in src):
        return "built"
    if any(f in kf["headers"] or f in kf["built"] for f in hdr):
        return "built"      # a header compiled code includes, even when the record's .c files aren't built
    if kf["present"] is not None and not any(f in kf["present"] for f in files):
        return "not-present"
    if not src and not hdr:
        dirs = kf.get("built_dirs", {""})
        return "unknown" if any(os.path.dirname(f) in dirs for f in files) else "not-built"
    return "not-built"


def load_rules(path):
    """Kernel rule rows `| linux | files:net/sched/ net/core/rtnetlink.c | status | note |`
    -> [(patterns, status, note)], in table order."""
    rules = []
    if not path or not os.path.exists(path):
        return rules
    with open(path, encoding="utf-8") as f:
        for line in f:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 3 and cells[0].strip("`") == "linux" and cells[1].strip("`").startswith("files:"):
                pats = [p for p in re.split(r"[,\s]+", cells[1].strip("`")[6:]) if p.strip("`")]
                if pats:
                    rules.append(([p.strip("`") for p in pats], cells[2], cells[3] if len(cells) > 3 else ""))
    return rules


def rule_matches(pat, f):
    if pat.endswith("/"):
        return f.startswith(pat)
    return fnmatch.fnmatchcase(f, pat)


def rule_for(rules, files, aliases=None):
    """The first rule whose patterns cover every file that decides the record: its
    .c/.S files, or its headers when it names none. A file also matches under its
    older name in this tree (aliases). -> (status, note) or None."""
    key = [f for f in files if f.endswith(KSRC)] or [f for f in files if f.endswith(".h")] or files
    aliases = aliases or {}
    for pats, status, note in rules:
        if key and all(any(rule_matches(p, f) or (f in aliases and rule_matches(p, aliases[f])) for p in pats)
                       for f in key):
            return status, "[files:%s] %s" % (" ".join(pats), note)
    return None


def kernel_area(files):
    """Subsystem of a record for grouping: net/netfilter, fs/ext4, drivers/net/ppp, ..."""
    f = next((f for f in files if f.endswith(KSRC)), files[0] if files else "")
    parts = os.path.dirname(f).split("/")
    n = 3 if parts[0] in ("drivers", "sound", "arch") or parts[2:3] == ["netfilter"] else 2
    return "/".join(parts[:n]) or "?"


def evaluate_kernel(name, ver, d, details, waivers, rules, kmap, kf):
    """Classify the kernel's records. Explicit waiver rows first, then the
    automatic "not built"/"not present" classes, then rule rows; the rest is open.
    Returns (open_rows, waived_rows, auto, classes, (name, ver, n_open, n_waived, top));
    open rows carry (..., class, files); auto is {class: [cve]}; classes {cve: class}."""
    open_rows, waived_rows = [], []
    auto = {c: [] for c in KAUTO}
    classes = {}
    top = None
    for cve, e in sorted(d.items()):
        files = kmap.get(cve)
        cls = "unmapped" if files is None else kernel_class(files, kf)
        files = files or []
        vs = [details[i] for i in e["ids"] if i in details]
        sc = max([s for s in map(score, vs) if s is not None], default=None)
        summ = next((v.get("summary") or v.get("details", "") for v in vs if v.get("summary") or v.get("details")), "")
        summ = " ".join(summ.replace("In the Linux kernel, the following vulnerability has been resolved:", "")
                        .split())[:110]
        row = (sc, cve, name, ver, "+".join(sorted(e["sources"])), summ)
        wv = waived(waivers, name, cve, ver)
        if not wv and cls in auto:
            auto[cls].append(cve)
            classes[cve] = cls
            continue
        if not wv:
            wv = rule_for(rules, files, kf.get("aliases"))
        if wv and not needs_review(wv):
            waived_rows.append(row + (wv,))
            classes[cve] = "waived"
            continue
        if wv:
            row = row[:5] + ("[needs review: %s] %s" % (wv[1][:60], row[5]),)
        open_rows.append(row + (cls, files))
        classes[cve] = "open-" + cls
        if sc is not None and (top is None or sc > top):
            top = sc
    return open_rows, waived_rows, auto, classes, (name, ver, len(open_rows), len(waived_rows), top)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="OSV.dev vulnerability report for an SBOM from sbom.py.")
    ap.add_argument("sbom")
    ap.add_argument("-w", "--waivers", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                             "..", "docs", "CVE-WAIVERS.md"))
    ap.add_argument("-o", "--output", help="also write the report here")
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--max-list", type=int, default=60, help="open findings listed in full (rest counted)")
    ap.add_argument("--kernel-files", help="kernel-files.py output for this image: classify the kernel records "
                                           "by the files they touch (without it they are only counted)")
    ap.add_argument("--kernel-map", default=KERNEL_MAP, help="kernel-cvemap.py output (default: %(default)s)")
    ap.add_argument("--kernel-tsv", help="with --kernel-files: write every kernel record's class and files here")
    args = ap.parse_args()

    with open(args.sbom, encoding="utf-8") as f:
        bom = json.load(f)
    comps = [(c["name"], c.get("version")) for c in bom.get("components", [])]
    fw = ((bom.get("metadata") or {}).get("component") or {}).get("version", "?")
    waivers = load_waivers(args.waivers)
    rules = load_rules(args.waivers)

    lines = []
    out = lines.append
    out("CVE check (OSV.dev) for Blue Cave NG %s, %s" % (fw, datetime.datetime.now(datetime.timezone.utc)
                                                           .strftime("%Y-%m-%d %H:%M UTC")))
    out("waivers: %s (%d entries, %d kernel file rules)" % (os.path.relpath(args.waivers) if os.path.exists(args.waivers)
                                                            else "none", len(waivers), len(rules)))
    kmap = kf = None
    kmeta = {}
    if args.kernel_files:
        try:
            kf = load_kernel_files(args.kernel_files)
            kmap, kmeta = load_kernel_map(args.kernel_map)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as ex:
            out("kernel: file data could not be read (%s); kernel records only counted" % ex)
            kmap = kf = None
    out("")

    queries, owners = [], []
    not_covered = []
    for name, ver in comps:
        if name not in OSV_MAP or not ver:
            not_covered.append("%s %s" % (name, ver or "?"))
            continue
        for eco, pkg, tmpl in OSV_MAP[name]:
            v = tmpl.format(v=ver, u=ver.replace(".", "_"))
            queries.append({"package": {"name": pkg, "ecosystem": eco}, "version": v})
            owners.append((name, ver, eco))

    # the kernel's query is slow (about 20 s per page of 1000): run it alongside
    kq = [i for i, o in enumerate(owners) if o[2] == "Linux"]
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=9)
    kfut = pool.submit(querybatch, [queries[i] for i in kq], max(args.timeout, 120)) if kq else None
    rest = [i for i in range(len(queries)) if i not in kq]
    try:
        ids = [[] for _ in queries]
        for i, r in zip(rest, querybatch([queries[i] for i in rest], args.timeout)):
            ids[i] = r
    except (urllib.error.URLError, OSError, ValueError, KeyError) as ex:
        out("OSV.dev could not be queried (%s); no vulnerability data in this report." % ex)
        out("not covered: %s" % ", ".join(not_covered))
        pool.shutdown(wait=False, cancel_futures=True)
        return finish(lines, args.output)

    # package -> {cve: {"sources": set, "ids": set}}
    found = {}
    kernel = {}
    for (name, ver, eco), vids in zip(owners, ids):
        d = found.setdefault((name, ver), {})
        for vid in vids:
            e = d.setdefault(cve_of(vid), {"sources": set(), "ids": set()})
            e["sources"].add(eco)
            e["ids"].add(vid)

    # details for everything except the kernel's thousands of records
    want = sorted({i for (n, v), d in found.items() if n != "linux" for e in d.values() for i in e["ids"]})
    details = {}
    errors = 0

    def fetch(vid):
        try:
            return vid, get(OSV + "/vulns/" + vid, args.timeout)
        except (urllib.error.URLError, OSError, ValueError):
            return vid, None

    for vid, v in pool.map(fetch, want):
        if v is None:
            errors += 1
        else:
            details[vid] = v
    kernel_error = None
    if kfut:
        try:
            for i, r in zip(kq, kfut.result()):
                ids[i] = r
                name, ver, eco = owners[i]
                d = found.setdefault((name, ver), {})
                for vid in r:
                    e = d.setdefault(cve_of(vid), {"sources": set(), "ids": set()})
                    e["sources"].add(eco)
                    e["ids"].add(vid)
                kernel[(name, ver)] = len(r)
        except (urllib.error.URLError, OSError, ValueError, KeyError) as ex:
            kernel_error = str(ex)

    # with file data, the kernel records that stay open get details (score, summary) too
    kres = {}
    if kf is not None:
        want = sorted({i for (n, v), d in found.items() if n == "linux" for cve, e in d.items()
                       if waived(waivers, n, cve, v) or cve not in kmap or kernel_class(kmap[cve], kf) not in KAUTO
                       for i in e["ids"]})
        for vid, v in pool.map(fetch, want):
            if v is None:
                errors += 1
            else:
                details[vid] = v
        for key in [k for k in found if k[0] == "linux"]:
            kres[key] = evaluate_kernel(key[0], key[1], found.pop(key), details, waivers, rules, kmap, kf)
    pool.shutdown()

    open_rows, waived_rows, pkgs, fixed_rows, folded = evaluate(found, details, waivers)
    k_open = [r for res in kres.values() for r in res[0]]
    waived_rows += [r for res in kres.values() for r in res[1]]
    pkgs += [res[4] for res in kres.values()]
    per_pkg = []
    for name, ver, n_open, n_waived, top in pkgs:
        srcs = "+".join(sorted({eco for (n, v, eco) in owners if (n, v) == (name, ver)}))
        per_pkg.append((name, ver, srcs, n_open, n_waived, top))

    total_open = sum(p[3] for p in per_pkg if p[0] != "linux")
    n_review = sum(1 for r in open_rows if r[5].startswith("[needs review"))
    out("summary: %d packages in the SBOM, %d checked, %d not covered; %d open vulnerabilities outside the "
        "kernel (%d marked needs review), %d waived" % (len(comps), len(per_pkg), len(not_covered), total_open,
                                                         n_review, sum(p[4] for p in per_pkg)))
    out("not counted: %d fixed per Debian versions (listed below), %d Debian advisories (DSA/DLA) folded "
        "into their CVE records" % (len(fixed_rows), folded))
    for name, ver, srcs, _, _, _ in per_pkg:
        deb = debian_name(name)
        tmpl = next((t for eco, _, t in OSV_MAP.get(name, []) if eco == "Debian"), "")
        if not deb or not ver:
            continue
        ours = split_debian(tmpl.format(v=ver, u=ver))[0]
        eps = debian_epochs([details[i] for e in found[(name, ver)].values() for i in e["ids"] if i in details], deb)
        if eps and ours not in eps:
            out("note: Debian %s versions use epoch %s, OSV_MAP queries epoch %d: fix the template"
                % (deb, "/".join(map(str, sorted(eps))), ours))
    for (name, ver), n in kernel.items():
        if (name, ver) in kres:
            ko, kw, auto, classes, _ = kres[(name, ver)]
            n_rule = sum(1 for r in kw if r[6][1].startswith("[files:"))
            out("kernel %s: %d OSV records (Linux CNA), matched by the files they touch (%s, vulns.git %s %s; "
                "%s: %d source files built%s):" % (
                    ver, n, os.path.basename(args.kernel_map), str(kmeta.get("commit", "?"))[:12],
                    str(kmeta.get("commit_date", "?"))[:10], os.path.basename(args.kernel_files), len(kf["built"]),
                    ", %d modules built but not in the image" % len(kf["not_shipped"]) if kf["not_shipped"] else ""))
            out("  %d open (%d needs review, %d without file data, %d only build files), %d waived (%d by file rule), "
                "%d not built, %d not present in %s" % (
                    len(ko), sum(1 for r in ko if r[5].startswith("[needs review")),
                    sum(1 for r in ko if r[6] == "unmapped"), sum(1 for r in ko if r[6] == "unknown"),
                    len(kw), n_rule, len(auto["not-built"]), len(auto["not-present"]),
                    kf["kernel"] or ver) + ("" if kf["present"] is not None else " (no presence data: counted as not built)"))
            if kf["kernel"] and kf["kernel"] != ver:
                out("  note: the kernel files are for %s, the SBOM says %s" % (kf["kernel"], ver))
            if args.kernel_tsv:
                with open(args.kernel_tsv, "w", encoding="utf-8") as f:
                    for cve in sorted(classes, key=lambda c: (int(c.split("-")[1]), int(c.split("-")[2]))
                                      if re.fullmatch(r"CVE-\d+-\d+", c) else (0, 0)):
                        f.write("%s\t%s\t%s\n" % (cve, classes[cve], " ".join(kmap.get(cve, []))))
        else:
            out("kernel %s: %d OSV records (Linux CNA, mostly drivers/subsystems not built here); not listed "
                "(no --kernel-files), %d waived" % (ver, n, sum(1 for r in waived_rows if r[2] == "linux")))
    if kernel_error:
        out("kernel: the OSV query failed (%s); not checked" % kernel_error)
    if errors:
        out("note: details of %d records could not be fetched (no score/summary for them)" % errors)
    out("")
    out("%-16s %-14s %-11s %5s %6s %5s" % ("package", "version", "source", "open", "waived", "max"))
    for name, ver, srcs, n_open, n_waived, top in sorted(per_pkg, key=lambda p: (-(p[5] or 0), -p[3], p[0])):
        out("%-16s %-14s %-11s %5d %6d %5s" % (name, ver, srcs, n_open, n_waived,
                                               "%.1f" % top if top is not None else "-"))
    out("")
    out("open (highest CVSS first; GIT = upstream ranges, Debian = approximate, see --help):")
    open_rows.sort(key=lambda r: (-(r[0] or 0), r[2], r[1]))
    for r in open_rows[:args.max_list]:
        out("  %-16s %4s  %-12s %-7s %s" % (r[1], "%.1f" % r[0] if r[0] is not None else "?", r[2], r[4], r[5]))
    if len(open_rows) > args.max_list:
        rest = open_rows[args.max_list:]
        out("  ... %d more: %s" % (len(rest), " ".join("%s(%s)" % (r[1], r[2]) for r in rest)))
    if kres:
        out("")
        out("kernel open (built code, by subsystem; files from the kernel CNA record):")
        areas = {}
        for r in k_open:
            area = kernel_area([kf["aliases"].get(f, f) for f in r[7]]) if r[6] != "unmapped" else "(no file data)"
            areas.setdefault(area, []).append(r)
        for a in sorted(areas, key=lambda a: (-len(areas[a]), a)):
            out("  %s (%d)" % (a, len(areas[a])))
            for r in sorted(areas[a], key=lambda r: (-(r[0] or 0), r[1])):
                out("    %-16s %4s  %s" % (r[1], "%.1f" % r[0] if r[0] is not None else "-", r[5]))
    out("")
    out("waived (%s):" % os.path.basename(args.waivers))
    for r in sorted(waived_rows, key=lambda r: (r[2], r[1])):
        out("  %-16s %-12s %-14s %s" % (r[1], r[2], r[6][0], r[6][1][:90]))
    unmatched = sorted({"%s %s" % (k[1], k[0].split("@")[0]) for k in waivers} -
                       {"%s %s" % (r[1], r[2]) for r in waived_rows + open_rows + k_open} -
                       {"%s linux" % c for res in kres.values() for c in res[3]})
    if unmatched:
        out("  (waivers with no matching OSV record for this image: %d)" % len(unmatched))
    out("")
    out("fixed per Debian (Debian-only finding; Debian imported an upstream version with the fix (-1 upload) that is ours or older):")
    for name in sorted({r[2] for r in fixed_rows}):
        rows = sorted((r for r in fixed_rows if r[2] == name), key=lambda r: r[1])
        out("  %-16s %s" % (name, " ".join("%s(%s)" % (r[1], r[6]) for r in rows)))
    out("")
    out("not covered (no OSV mapping or no version): %s" % ", ".join(not_covered))
    return finish(lines, args.output)


def finish(lines, path):
    text = "\n".join(lines) + "\n"
    sys.stdout.write(text)
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError) as ex:
        print("cvecheck: %s" % ex, file=sys.stderr)
        sys.exit(2)
