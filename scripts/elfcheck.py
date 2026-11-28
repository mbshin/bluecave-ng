#!/usr/bin/env python3
"""Static loader check of a rootfs: missing DT_NEEDED and unresolved symbols."""
import os, subprocess, sys, re, collections
root = sys.argv[1]
LIBDIRS = ['lib', 'usr/lib', 'usr/lib/ossl-modules']
def readelf(args, f):
    try: return subprocess.run(['readelf', '-W'] + args + [f], capture_output=True, text=True).stdout
    except Exception: return ''
def is_elf(p):
    try:
        with open(p, 'rb') as fh: return fh.read(4) == b'\x7fELF'
    except Exception: return False
elves = []
for d, _, fs in os.walk(root):
    for n in fs:
        p = os.path.join(d, n)
        if not os.path.islink(p) and is_elf(p): elves.append(p)
info = {}
def load(p):
    if p in info: return info[p]
    dyn = readelf(['-d'], p)
    needed = re.findall(r'\(NEEDED\)\s+Shared library: \[(.+?)\]', dyn)
    syms = readelf(['--dyn-syms'], p)
    und, exp = set(), set()
    for line in syms.splitlines():
        c = line.split()
        if len(c) < 8 or not c[0].endswith(':'): continue
        typ, bind, ndx, name = c[3], c[4], c[6], c[7].split('@')[0]
        if ndx == 'UND':
            if bind != 'WEAK' and name: und.add(name)
        elif bind in ('GLOBAL', 'WEAK') and name: exp.add(name)
    info[p] = (needed, und, exp); return info[p]
def find(lib):
    for d in LIBDIRS:
        q = os.path.join(root, d, lib)
        if os.path.exists(q): return os.path.realpath(q)
    return None
missing_lib = collections.defaultdict(list); unresolved = {}
for p in elves:
    needed, und, _ = load(p)
    # closure of needed libs (breadth-first, like the loader's global scope)
    seen, order, queue = set(), [], list(needed)
    while queue:
        l = queue.pop(0)
        if l in seen: continue
        seen.add(l); q = find(l)
        if not q: missing_lib[l].append(os.path.relpath(p, root)); continue
        order.append(q); queue += load(q)[0]
    avail = set()
    for q in order: avail |= load(q)[2]
    avail |= load(p)[2]
    bad = sorted(s for s in und - avail if not s.startswith('_gp'))
    if bad and needed: unresolved[os.path.relpath(p, root)] = bad
print(f"ELF files: {len(elves)}")
print(f"\nMissing DT_NEEDED libraries: {len(missing_lib)}")
for l, users in sorted(missing_lib.items()): print(f"  {l}: {', '.join(sorted(users)[:6])}{' ...' if len(users)>6 else ''}")
print(f"\nFiles with unresolved symbols: {len(unresolved)}")
for f, bad in sorted(unresolved.items()): print(f"  {f}: {' '.join(bad[:12])}{' ...(+%d)'%(len(bad)-12) if len(bad)>12 else ''}")
