#!/usr/bin/env python3
"""Offline tests for cvecheck.py (version matching, waivers, classification,
kernel records by file), kernel-files.py, kernel-cvemap.py and sbom.py
(symlinks inside the rootfs, second copies of a package).

    python3 -I scripts/test_cvecheck.py

Standard library only; no network: the OSV records below are trimmed
fixtures in the shape api.osv.dev returns.
"""

import importlib.util
import json
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cvecheck  # noqa: E402
import sbom  # noqa: E402


def debian_record(vid, pkg, *fixes, summary="x"):
    """A DEBIAN-CVE record with one affected entry per Debian release;
    a fix of None means "no fix in that release yet"."""
    aff = []
    for rel, fixed in enumerate(fixes, 12):
        events = [{"introduced": "0"}] + ([{"fixed": fixed}] if fixed else [])
        aff.append({"package": {"ecosystem": "Debian:%d" % rel, "name": pkg},
                    "ranges": [{"type": "ECOSYSTEM", "events": events}]})
    return {"id": vid, "summary": summary, "affected": aff}


FIXTURES = {
    # dnsmasq 2.93: Debian 12 has no fix, 13 patched 2.91, 14 fixed by importing 2.93
    "DEBIAN-CVE-2026-12725": debian_record("DEBIAN-CVE-2026-12725", "dnsmasq", None, "2.91-1+deb13u2", "2.93-1"),
    # no fix anywhere: stays open
    "DEBIAN-CVE-2026-93007": debian_record("DEBIAN-CVE-2026-93007", "dnsmasq", None, None, None),
    # fixed only by Debian patches on old versions: says nothing about 2.93
    "DEBIAN-CVE-2026-1": debian_record("DEBIAN-CVE-2026-1", "dnsmasq", "2.89-1+deb12u1", "2.90-4", None),
    # fixed upstream after our version
    "DEBIAN-CVE-2026-2": debian_record("DEBIAN-CVE-2026-2", "dnsmasq", "2.94-1"),
    # samba with epoch and +dfsg: 4.x fix, ours is 3.6.25
    "DEBIAN-CVE-2018-1057": debian_record("DEBIAN-CVE-2018-1057", "samba", "2:4.7.4+dfsg-2"),
    "DEBIAN-CVE-2015-0240": debian_record("DEBIAN-CVE-2015-0240", "samba", "2:3.6.25+dfsg-1"),
    "DSA-3514-1": {"id": "DSA-3514-1", "upstream": ["CVE-2015-7560"], "affected": []},
    "CVE-2026-85091": {"id": "CVE-2026-85091", "summary": "zlib gzwrite",
                       "severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}]},
}


def found(name, ver, entries):
    """{(name, ver): {key: {"sources", "ids"}}} from [(key, source, id)]."""
    d = {}
    for key, src, vid in entries:
        e = d.setdefault(key, {"sources": set(), "ids": set()})
        e["sources"].add(src)
        e["ids"].add(vid)
    return {(name, ver): d}


class DpkgCompare(unittest.TestCase):
    def test_order(self):
        c = cvecheck.dpkg_cmp_part
        self.assertEqual(c("2.93", "2.93"), 0)
        self.assertLess(c("2.9", "2.10"), 0)
        self.assertGreater(c("2.93", "2.91"), 0)
        self.assertLess(c("1.0~rc1", "1.0"), 0)       # ~ sorts before everything
        self.assertGreater(c("1.0a", "1.0"), 0)
        self.assertLess(c("1.0+dfsg", "1.0.1"), 0)
        self.assertEqual(c("01.002", "1.2"), 0)        # leading zeros
        self.assertGreater(c("2026.94", "2026.90"), 0)
        self.assertLess(c("0.9.8", "1.0.22"), 0)

    def test_split(self):
        self.assertEqual(cvecheck.split_debian("2:4.1.17+dfsg-2+deb8u1"), (2, "4.1.17+dfsg", "2+deb8u1"))
        self.assertEqual(cvecheck.split_debian("2.93-1"), (0, "2.93", "1"))
        self.assertEqual(cvecheck.split_debian("2.93"), (0, "2.93", ""))
        self.assertEqual(cvecheck.split_debian("1:1.30.1-6"), (1, "1.30.1", "6"))


class DebianFixed(unittest.TestCase):
    def test_import_of_our_version(self):
        self.assertEqual(cvecheck.debian_fixed(FIXTURES["DEBIAN-CVE-2026-12725"], "dnsmasq", "2.93"), "2.93-1")

    def test_newer_than_fix(self):
        self.assertEqual(cvecheck.debian_fixed(FIXTURES["DEBIAN-CVE-2026-12725"], "dnsmasq", "2.94"), "2.93-1")

    def test_older_than_fix(self):
        self.assertIsNone(cvecheck.debian_fixed(FIXTURES["DEBIAN-CVE-2026-12725"], "dnsmasq", "2.92"))

    def test_no_fix(self):
        self.assertIsNone(cvecheck.debian_fixed(FIXTURES["DEBIAN-CVE-2026-93007"], "dnsmasq", "2.93"))

    def test_patch_revisions_dont_count(self):
        # 2.89-1+deb12u1 and 2.90-4 are Debian patches (cf. KRACK: 2.4-1.1)
        self.assertIsNone(cvecheck.debian_fixed(FIXTURES["DEBIAN-CVE-2026-1"], "dnsmasq", "2.93"))

    def test_epoch_and_dfsg(self):
        self.assertIsNone(cvecheck.debian_fixed(FIXTURES["DEBIAN-CVE-2018-1057"], "samba", "3.6.25"))
        self.assertEqual(cvecheck.debian_fixed(FIXTURES["DEBIAN-CVE-2015-0240"], "samba", "3.6.25"),
                         "2:3.6.25+dfsg-1")

    def test_other_package(self):
        self.assertIsNone(cvecheck.debian_fixed(FIXTURES["DEBIAN-CVE-2026-12725"], "dnsmasq-base", "2.93"))

    def test_epochs(self):
        self.assertEqual(cvecheck.debian_epochs([FIXTURES["DEBIAN-CVE-2018-1057"]], "samba"), {2})


WAIVERS_MD = """\
| package | CVE | status | note |
|---|---|---|---|
| dnsmasq | CVE-2026-93007 | needs-review | TCP pool |
| samba | CVE-2018-1057 | not-applicable | AD DC |
| hostapd, wpa_supplicant | CVE-2019-9494 | not-applicable | SAE not built |
| wpa_supplicant@0.6.10 | CVE-2017-13084 | not-applicable | no WPA |
| wpa_supplicant | CVE-2017-13084 | needs-review | PeerKey |
| dnsmasq | OSV-2022-312 | needs-review | fuzz |
| * | CVE-2014-0160 | not-applicable | test |
| package | CVE-YYYY-NNNN | status | (not an id) |
"""


class Waivers(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".md")
        with os.fdopen(fd, "w") as f:
            f.write(WAIVERS_MD)
        self.w = cvecheck.load_waivers(self.path)

    def tearDown(self):
        os.unlink(self.path)

    def test_parse(self):
        self.assertEqual(len(self.w), 8)
        self.assertEqual(self.w[("hostapd", "CVE-2019-9494")][0], "not-applicable")
        self.assertIn(("dnsmasq", "OSV-2022-312"), self.w)

    def test_lookup(self):
        self.assertEqual(cvecheck.waived(self.w, "wpa_supplicant", "CVE-2017-13084", "0.6.10")[0], "not-applicable")
        self.assertEqual(cvecheck.waived(self.w, "wpa_supplicant", "CVE-2017-13084", "2.6")[0], "needs-review")
        self.assertEqual(cvecheck.waived(self.w, "curl", "CVE-2014-0160", "8.17.0")[1], "test")
        self.assertIsNone(cvecheck.waived(self.w, "curl", "CVE-2000-1"))

    def test_needs_review(self):
        self.assertTrue(cvecheck.needs_review(("needs-review", "")))
        self.assertTrue(cvecheck.needs_review(("Needs review", "")))
        self.assertFalse(cvecheck.needs_review(("not-applicable", "")))
        self.assertFalse(cvecheck.needs_review(None))


class Evaluate(unittest.TestCase):
    def test_dnsmasq(self):
        f = found("dnsmasq", "2.93", [
            ("CVE-2026-12725", "Debian", "DEBIAN-CVE-2026-12725"),
            ("CVE-2026-93007", "Debian", "DEBIAN-CVE-2026-93007"),
            ("CVE-2026-1", "Debian", "DEBIAN-CVE-2026-1"),
            ("CVE-2026-2", "Debian", "DEBIAN-CVE-2026-2"),
        ])
        w = {("dnsmasq", "CVE-2026-93007"): ("needs-review", "TCP pool")}
        open_rows, waived_rows, pkgs, fixed_rows, folded = cvecheck.evaluate(f, FIXTURES, w)
        self.assertEqual([r[1] for r in fixed_rows], ["CVE-2026-12725"])
        self.assertEqual(sorted(r[1] for r in open_rows), ["CVE-2026-1", "CVE-2026-2", "CVE-2026-93007"])
        review = [r for r in open_rows if r[1] == "CVE-2026-93007"][0]
        self.assertTrue(review[5].startswith("[needs review: TCP pool]"))
        self.assertEqual(waived_rows, [])
        self.assertEqual(pkgs, [("dnsmasq", "2.93", 3, 0, None)])
        self.assertEqual(folded, 0)

    def test_samba_advisory_and_waiver(self):
        f = found("samba", "3.6.25", [
            ("CVE-2018-1057", "Debian", "DEBIAN-CVE-2018-1057"),
            ("DSA-3514-1", "Debian", "DSA-3514-1"),
            ("CVE-2015-0240", "Debian", "DEBIAN-CVE-2015-0240"),
        ])
        w = {("samba", "CVE-2018-1057"): ("not-applicable", "AD DC")}
        open_rows, waived_rows, pkgs, fixed_rows, folded = cvecheck.evaluate(f, FIXTURES, w)
        self.assertEqual(folded, 1)
        self.assertEqual([r[1] for r in waived_rows], ["CVE-2018-1057"])
        self.assertEqual([r[1] for r in fixed_rows], ["CVE-2015-0240"])
        self.assertEqual(open_rows, [])

    def test_git_finding_not_second_guessed(self):
        # a GIT (upstream range) hit stays open even if a Debian record says fixed
        f = found("dnsmasq", "2.93", [("CVE-2026-12725", "Debian", "DEBIAN-CVE-2026-12725"),
                                      ("CVE-2026-12725", "GIT", "CVE-2026-12725")])
        open_rows, _, _, fixed_rows, _ = cvecheck.evaluate(f, FIXTURES, {})
        self.assertEqual([r[1] for r in open_rows], ["CVE-2026-12725"])
        self.assertEqual(fixed_rows, [])

    def test_score(self):
        f = found("zlib", "1.3.2", [("CVE-2026-85091", "GIT", "CVE-2026-85091")])
        open_rows, _, pkgs, _, _ = cvecheck.evaluate(f, FIXTURES, {})
        self.assertEqual(open_rows[0][0], 9.8)
        self.assertEqual(pkgs[0][4], 9.8)


class Misc(unittest.TestCase):
    def test_cve_of(self):
        self.assertEqual(cvecheck.cve_of("DEBIAN-CVE-2020-1234"), "CVE-2020-1234")
        self.assertEqual(cvecheck.cve_of("OSV-2022-312"), "OSV-2022-312")
        self.assertEqual(cvecheck.cve_of("GHSA-x", {"aliases": ["CVE-2021-1"]}), "CVE-2021-1")

    def test_cvss3(self):
        self.assertEqual(cvecheck.cvss3("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"), 9.8)
        self.assertEqual(cvecheck.cvss3("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H"), 10.0)
        self.assertIsNone(cvecheck.cvss3("garbage"))

    def test_map_epochs(self):
        # Debian packages with an epoch must be queried with it
        tmpl = {name: t for name, ms in cvecheck.OSV_MAP.items() for eco, _, t in ms if eco == "Debian"}
        self.assertTrue(tmpl["samba"].startswith("2:"))
        self.assertTrue(tmpl["hostapd"].startswith("2:"))
        self.assertTrue(tmpl["busybox"].startswith("1:"))
        self.assertTrue(tmpl["pcre"].startswith("2:"))
        self.assertEqual(tmpl["dnsmasq"], "{v}")


def load_script(name):
    """Import scripts/<name>.py (file names with a dash)."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"),
                                                  os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


KF = {
    "kernel": "3.10.104",
    "built": ["net/netfilter/nf_conntrack_sip.c", "fs/cifs/connect.c", "net/core/sock.c", "arch/mips/kernel/traps.c"],
    "headers": ["include/net/sock.h", "include/linux/skbuff.h"],
    "present": ["net/netfilter/nf_conntrack_sip.c", "net/core/sock.c", "include/net/sock.h", "net/atm/clip.c",
                "include/net/ax25.h", "net/ax25/af_ax25.c", "arch/arm64/Kconfig", "Makefile", "net/ipv4/Kconfig",
                "net/sched/sch_qfq.c", "net/sched/act_api.c"],
    "aliases": {"fs/smb/client/connect.c": "fs/cifs/connect.c"},
    "modules_not_shipped": ["fs/ntfs/ntfs.ko"],
}

KMAP = {
    "CVE-2026-1": ["net/netfilter/nf_conntrack_sip.c"],                     # built
    "CVE-2026-2": ["net/atm/clip.c", "include/linux/atmdev.h"],             # not built
    "CVE-2026-3": ["drivers/gpu/drm/amd/amdgpu/amdgpu_vm.c"],               # not present
    "CVE-2026-4": ["fs/smb/client/connect.c"],                              # renamed: fs/cifs, built
    "CVE-2026-5": ["include/net/sock.h"],                                   # header only, included
    "CVE-2026-6": ["net/ax25/af_ax25.c", "include/net/ax25.h"],             # .c not built, header not included
    "CVE-2026-7": ["net/atm/clip.c", "include/net/sock.h"],                 # .c not built, header included
    "CVE-2026-8": ["arch/arm64/Kconfig"],                                   # build file, nothing built there
    "CVE-2026-9": ["Makefile"],                                             # build file: can't tell
    "CVE-2026-10": ["net/sched/sch_qfq.c"],                                 # present, not built (rule below)
    "CVE-2026-11": [],
}


class Kernel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.kfpath = os.path.join(self.tmp.name, "kernel-files.json")
        with open(self.kfpath, "w") as f:
            json.dump(KF, f)
        self.kf = cvecheck.load_kernel_files(self.kfpath)

    def tearDown(self):
        self.tmp.cleanup()

    def test_class(self):
        c = {cve: cvecheck.kernel_class(files, self.kf) for cve, files in KMAP.items()}
        self.assertEqual(c, {"CVE-2026-1": "built", "CVE-2026-2": "not-built", "CVE-2026-3": "not-present",
                             "CVE-2026-4": "built", "CVE-2026-5": "built", "CVE-2026-6": "not-built",
                             "CVE-2026-7": "built", "CVE-2026-8": "not-built", "CVE-2026-9": "unknown",
                             "CVE-2026-10": "not-built", "CVE-2026-11": "unknown"})

    def test_without_presence_data(self):
        kf = dict(self.kf, present=None, aliases={})
        self.assertEqual(cvecheck.kernel_class(KMAP["CVE-2026-3"], kf), "not-built")
        self.assertEqual(cvecheck.kernel_class(KMAP["CVE-2026-4"], kf), "not-built")

    def test_empty_kernel_files(self):
        with open(self.kfpath, "w") as f:
            json.dump({"built": []}, f)
        with self.assertRaises(ValueError):
            cvecheck.load_kernel_files(self.kfpath)

    def test_map_roundtrip(self):
        km = load_script("kernel-cvemap")
        path = os.path.join(self.tmp.name, "map.json")
        km.dump({k: v for k, v in KMAP.items()}, {"commit": "abc", "kernel": "3.10.104"}, path)
        cves, meta = cvecheck.load_kernel_map(path)
        self.assertEqual(cves, KMAP)
        self.assertEqual(meta["commit"], "abc")

    def test_rules(self):
        md = os.path.join(self.tmp.name, "w.md")
        with open(md, "w") as f:
            f.write("| package | CVE | status | note |\n|---|---|---|---|\n"
                    "| linux | CVE-2026-1 | backported | x |\n"
                    "| linux | `files:net/sched/ net/core/rtnetlink.c` | not-applicable | tc is root only |\n"
                    "| linux | files:net/netfilter/nf_conntrack_s*.c | needs-review | SIP |\n"
                    "| busybox | files:x/ | not-applicable | not a kernel row |\n")
        rules = cvecheck.load_rules(md)
        self.assertEqual([r[0] for r in rules], [["net/sched/", "net/core/rtnetlink.c"],
                                                 ["net/netfilter/nf_conntrack_s*.c"]])
        self.assertEqual(len(cvecheck.load_waivers(md)), 1)   # rule rows are not CVE rows
        self.assertEqual(cvecheck.rule_for(rules, ["net/sched/sch_qfq.c", "include/net/pkt_sched.h"])[0],
                         "not-applicable")
        self.assertEqual(cvecheck.rule_for(rules, ["net/core/rtnetlink.c"])[0], "not-applicable")
        self.assertIsNone(cvecheck.rule_for(rules, ["net/sched/sch_qfq.c", "net/core/dev.c"]))  # not all covered
        self.assertIsNone(cvecheck.rule_for(rules, ["net/core/rtnetlink.h"]))
        self.assertEqual(cvecheck.rule_for(rules, ["net/netfilter/nf_conntrack_sip.c"])[0], "needs-review")
        self.assertIsNone(cvecheck.rule_for(rules, []))

    def test_evaluate(self):
        d = {cve: {"sources": {"Linux"}, "ids": {cve}} for cve in KMAP}
        d["CVE-2026-99"] = {"sources": {"Linux"}, "ids": {"CVE-2026-99"}}             # newer than the map
        details = {"CVE-2026-1": {"summary": "netfilter: sip",
                                  "severity": [{"type": "CVSS_V3",
                                                "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}]},
                   "CVE-2026-5": {"details": "In the Linux kernel, the following vulnerability has been "
                                             "resolved:\n\nnet: sock fix\n\nlong text"}}
        waivers = {("linux", "CVE-2026-1"): ("backported", "NG18"),
                   ("linux", "CVE-2026-2"): ("needs-review", "ATM"),              # explicit row wins over auto
                   ("linux", "CVE-2026-6"): ("not-applicable", "AX.25 off")}
        rules = [(["fs/cifs/"], "not-applicable", "cifs off"), (["include/net/sock.h"], "needs-review", "sock")]
        o, w, auto, classes, pkg = cvecheck.evaluate_kernel("linux", "3.10.104", d, details, waivers, rules,
                                                             KMAP, self.kf)
        self.assertEqual(sorted(r[1] for r in w), ["CVE-2026-1", "CVE-2026-4", "CVE-2026-6"])
        self.assertTrue([r for r in w if r[1] == "CVE-2026-4"][0][6][1].startswith("[files:fs/cifs/]"))
        self.assertEqual(auto, {"not-built": ["CVE-2026-10", "CVE-2026-8"], "not-present": ["CVE-2026-3"]})
        self.assertEqual(sorted(r[1] for r in o), ["CVE-2026-11", "CVE-2026-2", "CVE-2026-5", "CVE-2026-7",
                                                    "CVE-2026-9", "CVE-2026-99"])
        rows = {r[1]: r for r in o}
        self.assertTrue(rows["CVE-2026-2"][5].startswith("[needs review: ATM]"))
        self.assertTrue(rows["CVE-2026-5"][5].startswith("[needs review: [files:include/net/sock.h] sock] net: sock fix"))
        self.assertFalse(rows["CVE-2026-7"][5].startswith("[needs review"))  # decided by its .c file, not the .h
        self.assertEqual(rows["CVE-2026-99"][6], "unmapped")
        self.assertEqual(classes["CVE-2026-3"], "not-present")
        self.assertEqual(classes["CVE-2026-9"], "open-unknown")
        self.assertEqual(pkg, ("linux", "3.10.104", 6, 3, None))

    def test_area(self):
        self.assertEqual(cvecheck.kernel_area(["include/net/x.h", "net/ipv4/netfilter/arp_tables.c"]),
                         "net/ipv4/netfilter")
        self.assertEqual(cvecheck.kernel_area(["drivers/net/ppp/ppp_generic.c"]), "drivers/net/ppp")
        self.assertEqual(cvecheck.kernel_area(["fs/ext4/inode.c"]), "fs/ext4")
        self.assertEqual(cvecheck.kernel_area(["Makefile"]), "?")


class KernelCveMap(unittest.TestCase):
    def test_can_affect(self):
        km = load_script("kernel-cvemap")
        k = km.vtuple("3.10.104")

        def cna(*versions):
            return {"affected": [{"versions": [{"version": "1da177e4", "lessThan": "abc", "status": "affected",
                                                "versionType": "git"}]},
                                 {"versions": [{"version": v, "status": "affected"} for v in versions] +
                                  [{"version": "0", "lessThan": versions[0] if versions else "0",
                                    "status": "unaffected", "versionType": "semver"}]}]}
        self.assertTrue(km.can_affect(cna("2.6.12"), k))
        self.assertTrue(km.can_affect(cna("3.10"), k))
        self.assertFalse(km.can_affect(cna("4.9"), k))
        self.assertTrue(km.can_affect(cna("5.4", "3.4"), k))     # introduced in 3.4, again in a 5.4 backport
        self.assertTrue(km.can_affect(cna(), k))                 # no version data: keep
        self.assertEqual(km.vtuple("6.8-rc1"), (6, 8))
        self.assertIsNone(km.vtuple("1da177e4"))

    def test_build(self):
        km = load_script("kernel-cvemap")
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "cve", "published", "2026"))
            recs = {"CVE-2026-1": ("2.6.12", ["net/a.c", "include/a.h"]), "CVE-2026-2": ("6.1", ["net/b.c"])}
            for cve, (ver, files) in recs.items():
                with open(os.path.join(d, "cve", "published", "2026", cve + ".json"), "w") as f:
                    json.dump({"containers": {"cna": {"affected": [
                        {"programFiles": files, "versions": [{"version": ver, "status": "affected"}]},
                        {"programFiles": files[:1]}]}}}, f)
            self.assertEqual(km.build(d, km.vtuple("3.10.104")), {"CVE-2026-1": ["include/a.h", "net/a.c"]})


CMD_SIP = """cmd_net/netfilter/nf_conntrack_sip.o := mips-gcc -Wp,-MD,x -nostdinc -include /home/builder/k/include/linux/kconfig.h -D__KERNEL__ -c -o net/netfilter/nf_conntrack_sip.o net/netfilter/nf_conntrack_sip.c

source_net/netfilter/nf_conntrack_sip.o := net/netfilter/nf_conntrack_sip.c

deps_net/netfilter/nf_conntrack_sip.o := \\
    $(wildcard include/config/nf/nat/needed.h) \\
  include/linux/module.h \\
  /home/builder/k/include/linux/kconfig.h \\
  /opt/toolchain/include/stdarg.h \\
  include/net/netfilter/nf_conntrack.h \\

net/netfilter/nf_conntrack_sip.o: $(deps_net/netfilter/nf_conntrack_sip.o)
"""


class KernelFiles(unittest.TestCase):
    def setUp(self):
        self.kfm = load_script("kernel-files")
        self.tmp = tempfile.TemporaryDirectory()
        k = self.k = os.path.join(self.tmp.name, "linux")

        def w(path, text=""):
            os.makedirs(os.path.dirname(os.path.join(k, path)), exist_ok=True)
            with open(os.path.join(k, path), "w") as f:
                f.write(text)
        w("Makefile", "VERSION = 3\nPATCHLEVEL = 10\nSUBLEVEL = 104\n")
        w("net/netfilter/.nf_conntrack_sip.o.cmd", CMD_SIP)
        w("net/netfilter/nf_conntrack_sip.c")
        for f in ("aops", "super"):
            w("fs/ntfs/.%s.o.cmd" % f, "cmd_fs/ntfs/%s.o := gcc -D__KERNEL__ -c\n\nsource_fs/ntfs/%s.o := fs/ntfs/%s.c\n\n"
              "deps_fs/ntfs/%s.o := \\\n  include/linux/fs.h \\\n\n" % (f, f, f, f))
        w("fs/ntfs/.ntfs.o.cmd", "cmd_fs/ntfs/ntfs.o := ld -r -o fs/ntfs/ntfs.o fs/ntfs/aops.o fs/ntfs/super.o ; "
                                 "scripts/mod/modpost fs/ntfs/ntfs.o\n")
        w("fs/ntfs/.ntfs.ko.cmd", "cmd_fs/ntfs/ntfs.ko := ld -r -T /x/module-common.lds -o fs/ntfs/ntfs.ko "
                                  "fs/ntfs/ntfs.o fs/ntfs/ntfs.mod.o\n")
        w("scripts/kconfig/.conf.o.cmd", "cmd_scripts/kconfig/conf.o := gcc -c -o scripts/kconfig/conf.o "
                                         "scripts/kconfig/conf.c\n\nsource_scripts/kconfig/conf.o := scripts/kconfig/conf.c\n")
        w("fs/cifs/connect.c")
        w("kernel/posix-timers.c")
        w("kernel/time/tick-common.c")
        w("net/socket.c")
        w("net/ieee802154/af_ieee802154.c")
        w("drivers/net/wireless/rtlwifi/pci.c")
        self.rootfs = os.path.join(self.tmp.name, "root")
        os.makedirs(os.path.join(self.rootfs, "lib", "modules", "3.10.104"))
        with open(os.path.join(self.rootfs, "lib", "modules", "3.10.104", "nf_nat.ko"), "w"):
            pass
        self.map = os.path.join(self.tmp.name, "map.json")
        load_script("kernel-cvemap").dump({"CVE-2026-1": ["net/netfilter/nf_conntrack_sip.c", "fs/smb/client/connect.c",
                                                          "kernel/time/posix-timers.c", "net/ieee802154/socket.c",
                                                          "drivers/net/wireless/realtek/rtlwifi/pci.c",
                                                          "drivers/gpu/x.c"]}, {}, self.map)

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *extra):
        out = os.path.join(self.tmp.name, "kf.json")
        argv = sys.argv
        sys.argv = ["kernel-files.py", self.k, "--map", self.map, "-o", out] + list(extra)
        try:
            with open(os.devnull, "w") as null:
                err, sys.stderr = sys.stderr, null
                try:
                    self.assertEqual(self.kfm.main(), 0)
                finally:
                    sys.stderr = err
        finally:
            sys.argv = argv
        with open(out) as f:
            return json.load(f)

    def test_files(self):
        r = self.run_main()
        self.assertEqual(r["kernel"], "3.10.104")
        self.assertEqual(r["built"], ["fs/ntfs/aops.c", "fs/ntfs/super.c", "net/netfilter/nf_conntrack_sip.c"])
        self.assertEqual(r["headers"], ["include/linux/fs.h", "include/linux/kconfig.h", "include/linux/module.h",
                                        "include/net/netfilter/nf_conntrack.h"])
        self.assertEqual(r["modules_not_shipped"], [])
        self.assertEqual(r["present"], ["net/netfilter/nf_conntrack_sip.c"])
        self.assertEqual(r["aliases"], {"fs/smb/client/connect.c": "fs/cifs/connect.c",
                                        "kernel/time/posix-timers.c": "kernel/posix-timers.c",
                                        "drivers/net/wireless/realtek/rtlwifi/pci.c": "drivers/net/wireless/rtlwifi/pci.c"})

    def test_rootfs(self):
        r = self.run_main("--rootfs", self.rootfs)
        self.assertEqual(r["modules_not_shipped"], ["fs/ntfs/ntfs.ko"])
        self.assertEqual(r["built"], ["net/netfilter/nf_conntrack_sip.c"])
        self.assertNotIn("include/linux/fs.h", r["headers"])

    def test_not_built_tree(self):
        os.unlink(os.path.join(self.k, "net/netfilter/.nf_conntrack_sip.o.cmd"))
        for f in os.listdir(os.path.join(self.k, "fs/ntfs")):
            os.unlink(os.path.join(self.k, "fs/ntfs", f))
        sys.argv, argv = ["kernel-files.py", self.k], sys.argv
        try:
            with open(os.devnull, "w") as null:
                err, sys.stderr = sys.stderr, null
                try:
                    self.assertEqual(self.kfm.main(), 1)
                finally:
                    sys.stderr = err
        finally:
            sys.argv = argv


class Sbom(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        r = self.root = self.tmp.name
        for d in ("bin", "usr/sbin", "usr/lib", "lib"):
            os.makedirs(os.path.join(r, d))
        with open(os.path.join(r, "bin/wpa_supplicant"), "wb") as f:
            f.write(b"\0wpa_supplicant v2.6\0")
        with open(os.path.join(r, "usr/sbin/wpa_supplicant"), "wb") as f:
            f.write(b"\0wpa_supplicant v0.6.10\0")
        with open(os.path.join(r, "lib/libz.so.1.3.2"), "wb") as f:
            f.write(b"\0inflate 1.3.2 Copyright\0")
        os.symlink("/lib/libz.so.1.3.2", os.path.join(r, "usr/lib/libz.so.1"))  # absolute: inside the image
        os.symlink("libpcre.so.1.2.13", os.path.join(r, "usr/lib/libpcre.so.1"))  # dangling: package removed

    def tearDown(self):
        self.tmp.cleanup()

    def test_in_root(self):
        r = self.root
        self.assertEqual(sbom.in_root(r, os.path.join(r, "usr/lib/libz.so.1")), os.path.join(r, "lib/libz.so.1.3.2"))
        self.assertIsNone(sbom.in_root(r, os.path.join(r, "usr/lib/libpcre.so.1")))
        os.symlink("loop", os.path.join(r, "usr/lib/loop"))
        self.assertIsNone(sbom.in_root(r, os.path.join(r, "usr/lib/loop")))

    def test_detect(self):
        comps = {(c["name"], c["version"]) for c in sbom.detect(self.root, None)}
        self.assertIn(("wpa_supplicant", "2.6"), comps)
        self.assertIn(("wpa_supplicant", "0.6.10"), comps)
        self.assertIn(("zlib", "1.3.2"), comps)
        self.assertNotIn("pcre", {n for n, _ in comps})


if __name__ == "__main__":
    unittest.main(verbosity=1)
