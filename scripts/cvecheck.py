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
  Linux   the kernel's own CNA records (thousands for 3.10): counted, not listed.

Packages without a mapping are reported as "not covered". CVEs listed in the
waiver file (backported fixes, not applicable) are reported as waived.

Informational: exits 0 even when vulnerabilities are found or OSV can't be
reached (the report says so); 2 only for usage errors.
"""

import argparse
import concurrent.futures
import datetime
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request

OSV = "https://api.osv.dev/v1"
UA = "bluecave-ng-cvecheck/1"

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
    """Markdown table rows `| package | CVE-... | status | note |` -> {(pkg, cve): (status, note)}."""
    w = {}
    if not path or not os.path.exists(path):
        return w
    with open(path, encoding="utf-8") as f:
        for line in f:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 3 and re.fullmatch(r"CVE-\d{4}-\d+", cells[1]):
                for pkg in re.split(r"[,\s]+", cells[0].strip("`")):
                    if pkg:
                        w[(pkg, cells[1])] = (cells[2], cells[3] if len(cells) > 3 else "")
    return w


def waived(w, pkg, cve):
    return w.get((pkg, cve)) or w.get(("*", cve))


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="OSV.dev vulnerability report for an SBOM from sbom.py.")
    ap.add_argument("sbom")
    ap.add_argument("-w", "--waivers", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                             "..", "docs", "CVE-WAIVERS.md"))
    ap.add_argument("-o", "--output", help="also write the report here")
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--max-list", type=int, default=60, help="open findings listed in full (rest counted)")
    args = ap.parse_args()

    with open(args.sbom, encoding="utf-8") as f:
        bom = json.load(f)
    comps = [(c["name"], c.get("version")) for c in bom.get("components", [])]
    fw = ((bom.get("metadata") or {}).get("component") or {}).get("version", "?")
    waivers = load_waivers(args.waivers)

    lines = []
    out = lines.append
    out("CVE check (OSV.dev) for Blue Cave NG %s, %s" % (fw, datetime.datetime.now(datetime.timezone.utc)
                                                           .strftime("%Y-%m-%d %H:%M UTC")))
    out("waivers: %s (%d entries)" % (os.path.relpath(args.waivers) if os.path.exists(args.waivers)
                                     else "none", len(waivers)))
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
    pool.shutdown()

    open_rows, waived_rows, per_pkg = [], [], []
    for (name, ver), d in found.items():
        n_open = n_waived = 0
        top = None
        for cve, e in d.items():
            vs = [details[i] for i in e["ids"] if i in details]
            sc = max([s for s in map(score, vs) if s is not None], default=None)
            summ = next((v.get("summary") or v.get("details", "") for v in vs if v.get("summary") or v.get("details")), "")
            summ = " ".join(summ.split())[:110]
            row = (sc, cve, name, ver, "+".join(sorted(e["sources"])), summ)
            wv = waived(waivers, name, cve)
            if wv:
                n_waived += 1
                waived_rows.append(row + (wv,))
            else:
                n_open += 1
                if name != "linux":
                    open_rows.append(row)
                    if sc is not None and (top is None or sc > top):
                        top = sc
        srcs = "+".join(sorted({eco for (n, v, eco) in owners if (n, v) == (name, ver)}))
        per_pkg.append((name, ver, srcs, n_open, n_waived, top))

    total_open = sum(p[3] for p in per_pkg if p[0] != "linux")
    out("summary: %d packages in the SBOM, %d checked, %d not covered; %d open vulnerabilities outside the "
        "kernel, %d waived" % (len(comps), len(per_pkg), len(not_covered), total_open,
                               sum(p[4] for p in per_pkg)))
    for (name, ver), n in kernel.items():
        out("kernel %s: %d OSV records (Linux CNA, mostly drivers/subsystems not built here); not listed, "
            "%d waived" % (ver, n, sum(1 for r in waived_rows if r[2] == "linux")))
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
    out("")
    out("waived (%s):" % os.path.basename(args.waivers))
    for r in sorted(waived_rows, key=lambda r: (r[2], r[1])):
        out("  %-16s %-12s %-14s %s" % (r[1], r[2], r[6][0], r[6][1][:90]))
    unmatched = sorted({"%s %s" % k[::-1] for k in waivers} -
                       {"%s %s" % (r[1], r[2]) for r in waived_rows})
    if unmatched:
        out("  (waivers with no matching OSV record for this image: %d)" % len(unmatched))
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
