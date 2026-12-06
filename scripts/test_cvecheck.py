#!/usr/bin/env python3
"""Offline tests for cvecheck.py (version matching, waivers, classification)
and sbom.py (symlinks inside the rootfs, second copies of a package).

    python3 -I scripts/test_cvecheck.py

Standard library only; no network: the OSV records below are trimmed
fixtures in the shape api.osv.dev returns.
"""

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
