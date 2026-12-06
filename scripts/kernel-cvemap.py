#!/usr/bin/env python3
"""CVE -> source files map for the kernel, from the kernel CNA's records.

    kernel-cvemap.py VULNS_GIT [--kernel 3.10.104] [-o data/kernel-cve-files.json]

VULNS_GIT is a checkout of https://git.kernel.org/pub/scm/linux/security/vulns.git
(a shallow clone is enough: `git clone --depth 1 ...`). Each published record
`cve/published/<year>/<CVE>.json` names the files its fix touches
(`containers.cna.affected[].programFiles`). cvecheck.py uses this map with the
list of compiled files from kernel-files.py to tell the kernel records for code
that is built into the image from those for code that isn't.

Only records that can affect --kernel are kept (the first affected semver
version is that version or older, or the record has none), which keeps the
file small; OSV.dev's kernel ecosystem is built from the same records.

Output: JSON with the vulns.git commit it was taken from, a sorted table of
paths and one line per CVE with indexes into that table.
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys


def vtuple(v):
    """'3.10.104' -> (3, 10, 104); '6.8-rc1' -> (6, 8); None if not a version."""
    m = re.match(r"(\d+(?:\.\d+)*)", str(v))
    if not m or "." not in m.group(1):
        return None
    return tuple(int(x) for x in m.group(1).split("."))


def can_affect(cna, kernel):
    """False only when every semver range the record gives starts after `kernel`."""
    starts = []
    for a in cna.get("affected", []) or []:
        for v in a.get("versions", []) or []:
            if v.get("versionType") == "git" or v.get("status") != "affected":
                continue
            t = vtuple(v.get("version"))
            if t is not None:
                starts.append(t)
    return not starts or min(starts) <= kernel


def files_of(cna):
    return sorted({p for a in cna.get("affected", []) or [] for p in a.get("programFiles", []) or []
                   if isinstance(p, str) and p})


def git(repo, *args):
    try:
        return subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def build(repo, kernel):
    cves = {}
    for path in glob.glob(os.path.join(repo, "cve", "published", "*", "CVE-*.json")):
        cid = os.path.basename(path)[:-5]
        if not re.fullmatch(r"CVE-\d{4}-\d+", cid):
            continue
        with open(path, encoding="utf-8") as f:
            cna = (json.load(f).get("containers") or {}).get("cna") or {}
        if can_affect(cna, kernel):
            cves[cid] = files_of(cna)
    return cves


def dump(cves, meta, out):
    paths = sorted({p for fs in cves.values() for p in fs})
    idx = {p: i for i, p in enumerate(paths)}
    key = lambda c: (int(c.split("-")[1]), int(c.split("-")[2]))  # noqa: E731
    lines = ["{"]
    for k, v in meta.items():
        lines.append("%s: %s," % (json.dumps(k), json.dumps(v)))
    lines.append('"paths": [')
    lines.append(",\n".join(json.dumps(p) for p in paths))
    lines.append("],")
    lines.append('"cves": {')
    lines.append(",\n".join("%s: %s" % (json.dumps(c), json.dumps([idx[p] for p in cves[c]], separators=(",", ":")))
                            for c in sorted(cves, key=key)))
    lines.append("}}")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return len(paths)


def main():
    ap = argparse.ArgumentParser(description="CVE -> files map from the kernel CNA's vulns.git.")
    ap.add_argument("vulns", help="checkout of git.kernel.org/pub/scm/linux/security/vulns.git")
    ap.add_argument("--kernel", default="3.10.104", help="keep the records that can affect this version")
    ap.add_argument("-o", "--output", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                                            "data", "kernel-cve-files.json"))
    args = ap.parse_args()
    kernel = vtuple(args.kernel)
    if kernel is None:
        ap.error("bad --kernel")
    if not os.path.isdir(os.path.join(args.vulns, "cve", "published")):
        ap.error("%s: no cve/published (not a vulns.git checkout)" % args.vulns)
    cves = build(args.vulns, kernel)
    meta = {
        "source": "https://git.kernel.org/pub/scm/linux/security/vulns.git",
        "commit": git(args.vulns, "rev-parse", "HEAD"),
        "commit_date": git(args.vulns, "log", "-1", "--format=%cI"),
        "kernel": args.kernel,
        "records": len(cves),
    }
    n = dump(cves, meta, args.output)
    print("%d records (%d without files), %d paths -> %s" % (len(cves), sum(1 for v in cves.values() if not v), n,
                                                             args.output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
