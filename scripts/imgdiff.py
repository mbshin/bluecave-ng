#!/usr/bin/env python3
"""Compare two Blue Cave .trx images and explain every difference.

    imgdiff.py OLD.trx NEW.trx [-o report.txt] [-v] [--host NAME]

Builds are not bit-for-bit reproducible. This tool splits both images into
the squashfs rootfs, the LZMA kernel and the 64-byte ASUS trailer (the TRX and
uImage headers only hold CRCs, sizes and timestamps and are skipped), extracts
the rootfs with `unsquashfs` into a temporary directory and classifies every
file:

  identical    same bytes
  volatile     only build dates, times, build hosts or build users differ
               (the strings are shown), or archive timestamps/owners
  ordering     same content in another order (modules.dep, .tgz members)
  generated    regenerated with new random content by design (rom/dh2048.pem)
  immediates   code words differ only in their low 16 bits (MIPS lui/addiu/
               lw/sw immediates: addresses of strings that moved) and data
               words only in their low 16 bits (pointers to them), plus
               volatile strings
  UNEXPLAINED  anything else, including added/removed files and changed
               modes, owners or symlink targets

ELF files are compared section by section (parsed here, no binutils). Code
sections (SHF_EXECINSTR) must keep their size and may only differ in the low 16
bits of 4-byte words. In other sections the text strings of both versions are
aligned (difflib); changed strings must differ only in volatile parts (or be
the same strings in another order), and the bytes between strings are compared
as words at the offset that alignment gives, so data that moved because a
string before it got longer lines up again; such a word may differ in its low
16 bits, or by exactly a distance that data or a section moved (a pointer).
The kernel (raw binary) is compared like a data section.

Limits: a real change that only touches an instruction's 16-bit immediate, or
a pointer-sized word by exactly a known shift, passes as "immediates"; bytes
between a changed string and the next string are counted, not compared.

Exit status: 0 when nothing is UNEXPLAINED, 1 otherwise, 2 on errors.
Python 3 standard library only, plus `unsquashfs` (squashfs-tools).
"""

import argparse
import bisect
import collections
import difflib
import gzip
import hashlib
import io
import lzma
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import zlib

ORDER = ["identical", "volatile", "ordering", "generated", "immediates", "UNEXPLAINED"]
RANK = {c: i for i, c in enumerate(ORDER)}

# regenerated with new random content on every build: path -> required prefix
GENERATED = {
    "rom/dh2048.pem": b"-----BEGIN ",
}

# ASUS trailer (trx_asus): byte 36 is a checksum over the image, like the TRX CRC
TRAILER_DERIVED = {36}

BUILD_USERS = {"root", "builder", "runner"}

MONTHS = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
DAYS = r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*"
VOLATILE_RES = [
    # `uname -a` of the build host (samba's build info)
    re.compile(r"\bLinux \S+ \S+ #\d+\S* .*GNU/Linux"),
    re.compile(r"[A-Za-z_][\w.-]*@[A-Za-z0-9][\w.-]*"),                 # user@host
    re.compile(r"\b(?:19|20)\d\d[-/.]?\d\d[-/.]?\d\d"
               r"(?:[T _-]?\d\d:?\d\d(?::?\d\d(?:\.\d+)?)?)?(?:Z|[+-]\d\d:?\d\d)?(?!\d)"),
    re.compile(r"\b\d{1,2}:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)?(?!\d)"),
    re.compile(r"\b" + MONTHS + r"\s+\d{1,2}\b"),
    re.compile(r"\b\d{1,2}\s+" + MONTHS + r"\b"),
    re.compile(r"\b" + DAYS + r"\b"),
    re.compile(r"\b" + MONTHS + r"\b"),
    re.compile(r"\b(?:19|20)\d\d\b"),
    re.compile(r"\b(?:UTC|GMT|KST|CET|CEST|PST|PDT|EST|EDT)\b"),
    re.compile(r"\b[0-9a-f]{12}\b"),                                    # docker container hostname
    re.compile(r"(?<=070701[0-9A-Fa-f]{40})[0-9A-Fa-f]{8}"),            # cpio (newc) header mtime
    re.compile(r"(?<=\) )#\d+(?=\s|$)|#\d+(?= (?:SMP|PREEMPT)\b)"),       # kernel build count "#7 SMP"
]
TOK = "\x00"

STR_RE = re.compile(rb"[\x20-\x7e\t]{4,}")


def mask(s, hosts):
    for r in VOLATILE_RES:
        s = r.sub(TOK, s)
    for h in hosts:
        s = s.replace(h, TOK)
    if s in BUILD_USERS:
        s = TOK
    # adjacent volatile tokens with separators collapse into one
    return re.sub(TOK + r"[\s,:./()+-]*(?=" + TOK + ")", "", s)


def show(s):
    return repr(s[:110])


# ---------------------------------------------------------------- byte-level

def first_mismatch(a, b, i, j):
    """Offset k >= 0 of the first difference between a[i:] and b[j:], or None."""
    n = min(len(a) - i, len(b) - j)
    k, step = 0, 4096
    while k < n:
        s = min(step, n - k)
        if a[i + k: i + k + s] != b[j + k: j + k + s]:
            lo, hi = k, k + s
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if a[i + lo: i + mid] != b[j + lo: j + mid]:
                    hi = mid
                else:
                    lo = mid
            return lo
        k += s
        step = min(step * 2, 1 << 20)
    if len(a) - i != len(b) - j:
        return n
    return None


WORDISH = re.compile(r"[A-Za-z]{3}")


def texty(s):
    """Looks like text, not printable-looking binary such as pointer tables."""
    if len(s) < 6 or not WORDISH.search(s):
        return False
    good = sum(c.isalnum() or c in " %.,:;-_/()'\"=\t#@+[]<>" for c in s)
    return good >= 0.85 * len(s)


DATEISH = re.compile(r"^[\w :.,/()+\-@#~]{6,}$")


def text_runs(data, hosts):
    """Printable runs that are text, or a date/host string ("10:16:58")."""
    out = []
    for m in STR_RE.finditer(data):
        t = m.group().decode("ascii")
        if texty(t) or (DATEISH.match(t) and mask(t, hosts) != t):
            out.append((m.start(), m.end(), t))
    return out


class Diff:
    """Result of comparing two blobs."""

    def __init__(self):
        self.low = 0          # words differing only in the low 16 bits
        self.words = []       # (x, y) words differing beyond the low 16 bits
        self.shifts = set()   # offsets by which data moved (b_pos - a_pos)
        self.vol = []         # (old, new) volatile strings
        self.bad = []         # strings that differ otherwise
        self.reordered = 0    # strings found at another place
        self.skipped = 0      # non-string bytes inside changed-string regions
        self.size = None


def compare_words(a, b, endian, r):
    n = len(a) // 4
    wa = struct.unpack(endian + "%dI" % n, a[: n * 4])
    wb = struct.unpack(endian + "%dI" % n, b[: n * 4])
    for x, y in zip(wa, wb):
        if x != y:
            if (x ^ y) & 0xFFFF0000:
                r.words.append((x, y, -1))
            else:
                r.low += 1
    if a[n * 4:] != b[n * 4:]:
        r.words.append((None, None, -1))


def compare_blob(a, b, endian, hosts, code=False):
    """Code: same size, words may only differ in their low 16 bits (MIPS
    I-type immediates, including lui's).

    Data: the text strings of both blobs are aligned (difflib). Strings that
    changed must only differ in volatile parts, or be the same strings in
    another order. Between strings the bytes are compared as 4-byte words
    at the offset the alignment gives, so data that moved because a string
    before it changed length lines up again; a word may differ in its low 16
    bits or (see resolve) by exactly a distance that data moved."""
    r = Diff()
    if len(a) != len(b):
        r.size = (len(a), len(b))
    if code:
        if len(a) != len(b):
            r.words.append((None, None, -1))
        else:
            compare_words(a, b, endian, r)
        return r
    ra, rb = text_runs(a, hosts), text_runs(b, hosts)
    sm = difflib.SequenceMatcher(None, [t for _, _, t in ra], [t for _, _, t in rb], autojunk=False)
    gone, new = [], []
    jumps = []   # (a_from, a_to, b_to): a region with changed strings
    anchors = [(0, 0)]
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                anchors.append((ra[i1 + k][0], rb[j1 + k][0]))
            continue
        gone += [t for _, _, t in ra[i1:i2]]
        new += [t for _, _, t in rb[j1:j2]]
        a_from = ra[i1][0] if i1 < i2 else (ra[i1 - 1][1] if i1 else 0)
        b_from = rb[j1][0] if j1 < j2 else (rb[j1 - 1][1] if j1 else 0)
        a_to = ra[i2][0] if i2 < len(ra) else len(a)
        b_to = rb[j2][0] if j2 < len(rb) else len(b)
        jumps.append((a_from, b_from, a_to, b_to))
        if tag == "replace" and i2 - i1 == j2 - j1:
            r.vol += list(zip([t for _, _, t in ra[i1:i2]], [t for _, _, t in rb[j1:j2]]))
        else:
            r.vol += [(t, None) for _, _, t in ra[i1:i2]] + [(None, t) for _, _, t in rb[j1:j2]]
    # judge the changed strings as a whole
    if gone or new:
        # strings that are nothing but a date/host/user (smbd's "builder") may
        # appear without a counterpart (the old one was too short to be seen)
        mg = collections.Counter(m for m in (mask(t, hosts) for t in gone) if m != TOK)
        mn = collections.Counter(m for m in (mask(t, hosts) for t in new) if m != TOK)
        if mg != mn:
            r.bad = ["- %s" % show(t) for t in gone if mask(t, hosts) in (mg - mn)] + \
                    ["+ %s" % show(t) for t in new if mask(t, hosts) in (mn - mg)]
        elif collections.Counter(gone) == collections.Counter(new):
            r.reordered = len(gone)
            r.vol = []
        else:
            r.vol = [(x, y) for x, y in r.vol if x is None or y is None or x != y]
    r.shifts = {bj - ai for ai, bj in anchors} - {0}
    anc_a = [x for x, _ in anchors]
    starts_a = [x for x, _, _ in ra]
    cands = sorted(r.shifts | {0, 4, -4, 8, -8})
    # walk the bytes
    am, bm = memoryview(a), memoryview(b)
    ji = 0
    i = j = 0
    while True:
        k = first_mismatch(am, bm, i, j)
        if k is None:
            break
        p, q = i + k, j + k
        while ji < len(jumps) and jumps[ji][2] <= p:
            ji += 1
        if ji < len(jumps) and jumps[ji][0] <= p + 4:
            # inside a region whose strings changed: continue after it
            a_from, b_from, a_to, b_to = jumps[ji]
            r.skipped += max(0, len(bytes(am[a_from:a_to]).replace(b"\0", b"")) -
                             sum(len(t) for s, e, t in ra[bisect.bisect_left(starts_a, a_from):] if s < a_to))
            i, j = a_to, b_to
            ji += 1
            continue
        # data moved: realign at the string that starts the mismatch, or at the
        # next string when only NUL padding lies before it
        n = bisect.bisect_right(anc_a, p + 3)
        if n and anchors[n - 1][0] >= i and anchors[n - 1][1] - anchors[n - 1][0] != q - p:
            i, j = anchors[n - 1]
            continue
        if n < len(anchors) and anchors[n][0] - p <= 16 and anchors[n][1] - anchors[n][0] != q - p and \
                anchors[n][1] >= q and not (bytes(am[p:anchors[n][0]]).strip(b"\0") and
                                            bytes(bm[q:anchors[n][1]]).strip(b"\0")):
            i, j = anchors[n]
            continue
        if p >= len(a) or q >= len(b):
            if bytes(am[p:]).strip(b"\0") or bytes(bm[q:]).strip(b"\0"):
                r.words.append((None, None, -1))
            break
        # binary data (no strings to anchor on) after NUL padding that changed
        # length: try the distances data is known to have moved by
        nxt = realign(am, bm, p, q, cands)
        if nxt:
            i, j = nxt
            continue
        w = p & ~3
        v = w + (q - p)
        if (q - p) % 4 == 0 and w + 4 <= len(a) and v + 4 <= len(b):
            x, = struct.unpack_from(endian + "I", a, w)
            y, = struct.unpack_from(endian + "I", b, v)
            if not (x ^ y) & 0xFFFF0000:
                r.low += 1
            elif r.reordered and printable_or_nul(a[w:w + 4]) and printable_or_nul(b[v:v + 4]):
                r.skipped += 4  # short strings (< 4 chars) of a reordered table
            else:
                r.words.append((x, y, w))
        else:
            r.words.append((None, None, w))
        i, j = w + 4, v + 4
    return r


PRINTABLE_OR_NUL = re.compile(rb"^[\x00\x20-\x7e]{4}$")


def printable_or_nul(w):
    return bool(PRINTABLE_OR_NUL.match(w))


def realign(a, b, p, q, cands):
    """(i, j) where a[p:] continues in b if the bytes skipped on one side are
    NUL padding and the next 16 bytes (not all NUL) then match; else None."""
    d = q - p
    for d2 in cands:
        if d2 == d:
            continue
        if d2 > d:
            i, j = p, p + d2           # b has extra padding at q
            pad = b[q:j]
        else:
            i, j = q - d2, q           # a has extra padding at p
            pad = a[p:i]
        if j + 16 > len(b) or i + 16 > len(a) or bytes(pad).strip(b"\0"):
            continue
        nxt = bytes(a[i:i + 16])
        if nxt.strip(b"\0") and nxt == bytes(b[j:j + 16]):
            return i, j
    return None


def resolve(r, shifts):
    """Words that differ beyond the low 16 bits by exactly a distance that
    data moved are pointers to moved data. Keeps only the rest."""
    left = []
    for x, y, off in r.words:
        if x is not None and ((y - x) & 0xFFFFFFFF in {s & 0xFFFFFFFF for s in shifts}):
            r.low += 1
        else:
            left.append((x, y, off))
    r.words = left
    return r


def verdict(r, code=False):
    """(class, details) for one compared blob/section."""
    d = []
    for x, y in r.vol:
        if x is None:
            d.append("+ %s" % show(y))
        elif y is None:
            d.append("- %s" % show(x))
        else:
            d.append("%s -> %s" % (show(x), show(y)))
    if r.size and r.size[0] != r.size[1]:
        d.append("size %d -> %d" % r.size)
    if r.reordered:
        d.append("%d strings at other places (same strings, other order)" % r.reordered)
    if r.skipped:
        d.append("%d non-string bytes next to changed strings not compared" % r.skipped)
    if r.bad or r.words:
        out = []
        if r.words:
            out.append("%d %s differ beyond the low 16 bits" % (len(r.words), "instructions" if code else "words"))
            out += ["  at 0x%x: %08x -> %08x" % (o, x, y) for x, y, o in r.words[:6] if x is not None and o >= 0]
        if r.bad:
            out.append("strings differ beyond dates/hosts:")
            out += r.bad
        return "UNEXPLAINED", out + ["also: " + l for l in d if not l.startswith(("+ ", "- "))]
    if r.low:
        d.append("%d %s differ only in the low 16 bits" % (r.low, "instructions" if code else "words"))
        return "immediates", d
    if r.reordered:
        return "ordering", d
    if d:
        return "volatile", d
    return "identical", []


def explain_bytes(a, b, endian, hosts, code=False):
    r = compare_blob(a, b, endian, hosts, code)
    return verdict(resolve(r, r.shifts), code)


# ---------------------------------------------------------------- ELF

SHF_EXECINSTR = 0x4
SHT_NOBITS = 8


def parse_elf(data):
    """Minimal ELF parser: returns (endian, sections, header ranges) or None.
    sections: [(name, flags, offset, bytes, address)]."""
    if data[:4] != b"\x7fELF" or data[4] not in (1, 2) or data[5] not in (1, 2):
        return None
    e = "<" if data[5] == 1 else ">"
    try:
        if data[4] == 1:
            phoff, shoff = struct.unpack_from(e + "II", data, 0x1C)
            ehsize, phentsize, phnum, shentsize, shnum, shstrndx = struct.unpack_from(e + "6H", data, 0x28)
            ent = e + "10I"
        else:
            phoff, shoff = struct.unpack_from(e + "QQ", data, 0x20)
            ehsize, phentsize, phnum, shentsize, shnum, shstrndx = struct.unpack_from(e + "6H", data, 0x34)
            ent = e + "IIQQQQIIQQ"
        hdrs = [struct.unpack_from(ent, data, shoff + i * shentsize) for i in range(shnum)]
        if not hdrs or shstrndx >= len(hdrs):
            return None
        st = hdrs[shstrndx]
        strtab = data[st[4]: st[4] + st[5]]
        secs = []
        for h in hdrs:
            name, typ, flags, _addr, off, size = h[:6]
            nm = strtab[name: strtab.index(b"\0", name)].decode("ascii", "replace")
            body = b"" if typ == SHT_NOBITS else data[off: off + size]
            secs.append((nm, flags, off if typ != SHT_NOBITS else 0, body, _addr))
        meta = [(0, ehsize), (phoff, phoff + phnum * phentsize), (shoff, shoff + shnum * shentsize)]
        return e, secs, meta
    except (struct.error, ValueError, IndexError):
        return None


def gaps(data, ranges):
    out, pos = [], 0
    for s, e in sorted(r for r in ranges if r[1] > r[0]):
        if s > pos:
            out.append(data[pos:s])
        pos = max(pos, e)
    out.append(data[pos:])
    return b"".join(out)


def classify_elf(a, b, hosts):
    pa, pb = parse_elf(a), parse_elf(b)
    if not pa or not pb:
        return None
    e, sa, sb = pa[0], pa[1], pb[1]
    if [s[0] for s in sa] != [s[0] for s in sb]:
        return "UNEXPLAINED", ["ELF section list differs"]
    results = []
    shifts = set()
    for x, y in zip(sa, sb):
        if y[4] != x[4]:
            shifts.add(y[4] - x[4])
        if x[3] == y[3]:
            continue
        code = bool(x[1] & SHF_EXECINSTR)
        r = compare_blob(x[3], y[3], e, hosts, code)
        shifts |= {s + y[4] - x[4] for s in r.shifts}
        results.append((x, y, code, r))
    worst, details = "identical", []
    for x, y, code, r in results:
        c, d = verdict(resolve(r, shifts), code)
        if c == "identical":
            continue
        details.extend("%s: %s" % (x[0], l) for l in d)
        if RANK[c] > RANK[worst]:
            worst = c
    if worst == "UNEXPLAINED":
        return worst, [l for l in details if "UNEXPLAINED" not in l]
    if shifts:
        details.append("sections/data moved by %s bytes" % ", ".join("%+d" % s for s in sorted(shifts)))
    # ELF/program/section headers: offsets and sizes, which move with sections
    ha = b"".join(a[s:t] for s, t in pa[2])
    hb = b"".join(b[s:t] for s, t in pb[2])
    if ha != hb:
        if worst == "identical":
            return "UNEXPLAINED", ["only the ELF headers differ"]
        details.append("ELF headers differ (section offsets/sizes)")
    # bytes outside sections and headers (alignment padding)
    ga = gaps(a, [(s[2], s[2] + len(s[3])) for s in sa] + pa[2])
    gb = gaps(b, [(s[2], s[2] + len(s[3])) for s in sb] + pb[2])
    if ga != gb and (ga.strip(b"\0") or gb.strip(b"\0")):
        return "UNEXPLAINED", details + ["bytes outside any section differ"]
    if worst == "identical":
        return "UNEXPLAINED", ["differs, but no section or header does"]
    return worst, details


# ---------------------------------------------------------------- files

def is_text(d):
    return b"\0" not in d[:65536] and bool(STR_RE.search(d[:4096]))


def is_tar(d):
    return len(d) > 512 and d[257:262] == b"ustar"


def norm_dep(line):
    if b":" not in line:
        return line
    k, v = line.split(b":", 1)
    return k + b":" + b" ".join(sorted(v.split()))


def classify(path, a, b, hosts, depth=0):
    """Returns (class, [detail lines]) for two versions of one file."""
    if a == b:
        return "identical", []
    gen = GENERATED.get(path)
    if gen is not None and a.startswith(gen) and b.startswith(gen) and a.split(b"\n", 1)[0] == b.split(b"\n", 1)[0]:
        return "generated", ["regenerated at build time: %s" % a.split(b"\n", 1)[0].decode("ascii", "replace")]
    if depth < 3 and a[:2] == b"\x1f\x8b" == b[:2]:
        try:
            ua, ub = gzip.decompress(a), gzip.decompress(b)
        except (OSError, EOFError, zlib.error):
            ua = None
        if ua is not None:
            if ua == ub:
                return "volatile", ["gzip header only (timestamp)"]
            return classify(path + "!gunzip", ua, ub, hosts, depth + 1)
    if depth < 3 and is_tar(a) and is_tar(b):
        r = classify_tar(path, a, b, hosts, depth)
        if r:
            return r
    r = classify_elf(a, b, hosts)
    if r:
        return r
    if is_text(a) and is_text(b):
        la, lb = a.splitlines(), b.splitlines()
        if sorted(la) == sorted(lb):
            return "ordering", ["same %d lines in another order" % len(la)]
        if path.endswith(".dep") and sorted(map(norm_dep, la)) == sorted(map(norm_dep, lb)):
            return "ordering", ["same dependencies in another order"]
    return explain_bytes(a, b, ">", hosts)


def classify_tar(path, a, b, hosts, depth):
    try:
        ta = tarfile.open(fileobj=io.BytesIO(a))
        tb = tarfile.open(fileobj=io.BytesIO(b))
        ma, mb = ta.getmembers(), tb.getmembers()
    except tarfile.TarError:
        return None
    da, db = {m.name: m for m in ma}, {m.name: m for m in mb}
    if set(da) != set(db):
        return "UNEXPLAINED", ["members removed: %s" % sorted(set(da) - set(db))[:10],
                               "members added: %s" % sorted(set(db) - set(da))[:10]]
    worst, details = "identical", []
    owners = set()
    mtimes = 0
    if [m.name for m in ma] != [m.name for m in mb]:
        worst = "ordering"
        details.append("%d members in another order" % len(ma))
    for x in ma:
        y = db[x.name]
        if (x.type, x.mode, x.linkname, x.size) != (y.type, y.mode, y.linkname, y.size) and not x.isfile():
            return "UNEXPLAINED", ["%s: member type/mode/link differs" % x.name]
        if x.mode != y.mode:
            return "UNEXPLAINED", ["%s: member mode %o -> %o" % (x.name, x.mode, y.mode)]
        if (x.uid, x.gid, x.uname, x.gname) != (y.uid, y.gid, y.uname, y.gname):
            owners.add(("%s:%s" % (x.uname or x.uid, x.gname or x.gid), "%s:%s" % (y.uname or y.uid, y.gname or y.gid)))
        if x.mtime != y.mtime:
            mtimes += 1
        if x.isfile():
            c, d = classify("%s!%s" % (path, x.name), ta.extractfile(x).read(), tb.extractfile(y).read(),
                            hosts, depth + 1)
            if c != "identical":
                details.append("%s: %s" % (x.name, c))
                details.extend("  " + l for l in d[:4])
                if RANK[c] > RANK[worst]:
                    worst = c
    for o in sorted(owners):
        users = {u for s in o for u in s.split(":")}
        if not users <= BUILD_USERS | {"0", "1000"}:
            return "UNEXPLAINED", ["member owner %s -> %s" % o]
        details.append("member owners %s -> %s (build user)" % o)
    if mtimes:
        details.append("%d member mtimes differ" % mtimes)
    if worst == "identical":
        worst = "volatile" if (owners or mtimes) else "ordering"
        if not details:
            details.append("tar headers/padding only")
    return worst, details


# ---------------------------------------------------------------- image

def split_trx(data):
    """Returns {part: bytes}: rootfs (squashfs), kernel (decompressed),
    trailer (ASUS block). Headers (CRCs, sizes, timestamps) are left out."""
    if data[:4] != b"HDR0":
        raise ValueError("not a TRX image")
    s = data.find(b"hsqs")
    if s < 0:
        raise ValueError("no squashfs in image")
    used, = struct.unpack_from("<Q", data, s + 40)
    parts = {"rootfs": data[s: s + used]}
    i = s + used
    while True:
        i = data.find(b"\x27\x05\x19\x56", i)
        if i < 0 or i + 64 > len(data) - 64:
            break
        size, = struct.unpack_from(">I", data, i + 12)
        typ, comp = data[i + 30], data[i + 31]
        name = data[i + 32: i + 64].split(b"\0")[0].decode("ascii", "replace")
        body = data[i + 64: i + 64 + size]
        if typ == 2:  # IH_TYPE_KERNEL
            if comp == 3:
                # mkimage's LZMA stream has no end marker
                body = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(body)
            elif comp == 1:
                body = gzip.decompress(body)
            parts["kernel %s" % name] = body
        i += 64 + size
    parts["trailer"] = data[-64:]
    return parts


LIST_RE = re.compile(r"^(\S{10}) (\d+/\d+)\s+(\d+|\d+,\s*\d+) \d{4}-\d\d-\d\d \d\d:\d\d squashfs-root(.*)$")


def unsquash(blob, name, work):
    sq = os.path.join(work, name + ".sqfs")
    with open(sq, "wb") as f:
        f.write(blob)
    dest = os.path.join(work, name)
    lst = subprocess.run(["unsquashfs", "-lln", "-no-progress", sq],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
    # device nodes can't be created without root; their metadata is in the listing
    subprocess.run(["unsquashfs", "-no-xattrs", "-no-progress", "-d", dest, sq],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.unlink(sq)
    meta = {}
    for line in lst.decode("utf-8", "surrogateescape").splitlines():
        m = LIST_RE.match(line)
        if not m:
            continue
        mode, owner, size, rest = m.groups()
        target = ""
        if mode[0] == "l":
            rest, _, target = rest.partition(" -> ")
        path = rest.lstrip("/")
        if path:
            meta[path] = (mode, owner, size if mode[0] in "cb" else "", target)
    return dest, meta


def kernel_hosts(parts):
    """Build host and user from the kernel banner `Linux version V (user@host)`."""
    out = set()
    for k, v in parts.items():
        if k.startswith("kernel"):
            m = re.search(rb"Linux version \S+ \(([\w.-]+)@([\w.-]+)\)", v)
            if m:
                out.add(m.group(2).decode())
    return out


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


class Report:
    def __init__(self, verbose):
        self.lines, self.counts, self.verbose = [], collections.Counter(), verbose

    def out(self, s=""):
        self.lines.append(s)

    def add(self, cls, path, details):
        self.counts[cls] += 1
        if cls == "identical":
            return
        self.out("%-11s %s" % (cls, path))
        lim = len(details) if self.verbose or cls == "UNEXPLAINED" and len(details) <= 40 else 8
        for d in details[:lim]:
            self.out("              " + d)
        if len(details) > lim:
            self.out("              ... %d more (-v)" % (len(details) - lim))


def main():
    ap = argparse.ArgumentParser(description="Compare two .trx images and classify every difference.")
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("-o", "--output", help="also write the report to this file")
    ap.add_argument("-v", "--verbose", action="store_true", help="show every detail line")
    ap.add_argument("--host", action="append", default=[], help="extra build host name to treat as volatile")
    args = ap.parse_args()
    if not shutil.which("unsquashfs"):
        print("imgdiff: unsquashfs not found (install squashfs-tools)", file=sys.stderr)
        return 2

    rep = Report(args.verbose)
    rep.out("imgdiff %s" % os.path.basename(args.old))
    rep.out("     vs %s" % os.path.basename(args.new))
    rep.out("  old sha256 %s" % sha256(args.old))
    rep.out("  new sha256 %s" % sha256(args.new))
    with open(args.old, "rb") as f:
        pa = split_trx(f.read())
    with open(args.new, "rb") as f:
        pb = split_trx(f.read())
    hosts = sorted(kernel_hosts(pa) | kernel_hosts(pb) | set(args.host), key=len, reverse=True)
    rep.out("  build hosts (from the kernel banners): %s" % (", ".join(hosts) or "none"))
    rep.out("")

    for k in sorted(set(pa) | set(pb)):
        if k == "rootfs":
            continue
        label = "<%s>" % k
        if k not in pa or k not in pb:
            rep.add("UNEXPLAINED", label, ["only in the %s image" % ("new" if k in pb else "old")])
        elif k == "trailer":
            x = bytes(0 if i in TRAILER_DERIVED else c for i, c in enumerate(pa[k]))
            y = bytes(0 if i in TRAILER_DERIVED else c for i, c in enumerate(pb[k]))
            if x != y:
                rep.add("UNEXPLAINED", label, ["%s -> %s" % (pa[k].hex(), pb[k].hex())])
            elif pa[k] != pb[k]:
                rep.add("volatile", label, ["checksum byte only (derived from the image, like the TRX CRC)"])
            else:
                rep.add("identical", label, [])
        else:
            c, d = classify(label, pa[k], pb[k], hosts)
            rep.add(c, label, d)

    with tempfile.TemporaryDirectory(prefix="imgdiff.") as work:
        ra, ma = unsquash(pa.pop("rootfs"), "old", work)
        rb, mb = unsquash(pb.pop("rootfs"), "new", work)
        for path in sorted(set(ma) | set(mb)):
            if path not in ma or path not in mb:
                rep.add("UNEXPLAINED", path, ["only in the %s image" % ("new" if path in mb else "old")])
                continue
            x, y = ma[path], mb[path]
            if x != y:
                rep.add("UNEXPLAINED", path, ["metadata: %s -> %s" % (" ".join(filter(None, x)),
                                                                       " ".join(filter(None, y)))])
                continue
            if x[0][0] != "-":
                continue  # directories, symlinks (targets compared above), devices
            try:
                with open(os.path.join(ra, path), "rb") as f:
                    a = f.read()
                with open(os.path.join(rb, path), "rb") as f:
                    b = f.read()
            except OSError as ex:
                rep.add("UNEXPLAINED", path, ["not extracted: %s" % ex])
                continue
            c, d = classify(path, a, b, hosts)
            rep.add(c, path, d)

    rep.out("")
    rep.out("summary (files and image parts):")
    for c in ORDER:
        rep.out("  %-11s %d" % (c, rep.counts[c]))
    bad = rep.counts["UNEXPLAINED"]
    rep.out("result: %s" % ("every difference is explained" if not bad else "%d UNEXPLAINED" % bad))
    text = "\n".join(rep.lines) + "\n"
    sys.stdout.write(text)
    if args.output:
        with open(args.output, "w") as f:
            f.write(text)
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, lzma.LZMAError, subprocess.CalledProcessError) as ex:
        print("imgdiff: %s" % ex, file=sys.stderr)
        sys.exit(2)
