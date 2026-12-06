#!/usr/bin/env python3
"""The kernel source files that are compiled into a firmware image.

    kernel-files.py KERNEL_TREE [--rootfs DIR] [--map data/kernel-cve-files.json] [-o kernel-files.json]

KERNEL_TREE is the configured and built kernel tree (in the release workflow
`src/release/src-lantiq/linux/linux-3.10.104`). kbuild leaves a `.<obj>.cmd`
file next to every object it built, with the source file (`source_<obj> :=`),
every header it included (`deps_<obj> :=`) and the link command of composite
objects and modules. From these:

  built    the .c/.S files compiled for the target (vmlinux and modules;
           host tools such as scripts/kconfig are left out)
  headers  the headers those files include (tree-relative)
  present  the paths named in --map (kernel-cvemap.py output) that exist in
           the tree; with the map, cvecheck.py can tell code that isn't
           built from code this kernel version doesn't have at all
  aliases  map paths that don't exist under their current name but do under
           an older one (fs/smb/client/x.c -> fs/cifs/x.c, kernel/time/x.c ->
           kernel/x.c, drivers/net/wireless/realtek/rtlwifi/ ->
           drivers/net/wireless/rtlwifi/): RENAMES below, or, for a .c/.h/.S
           file whose directory doesn't exist in the tree, the same path with
           one or two directories left out, when that file exists

With --rootfs (the extracted image), modules that were built but are not in
the image's /lib/modules (crypto test modules, ntfs.ko, ...) don't count as
built. cvecheck.py --kernel-files reads the output. Standard library only;
the .cmd files are only parsed, nothing in the tree is run.
"""

import argparse
import json
import os
import re
import sys

SRC_EXT = (".c", ".S")

# later name -> name in older trees (prefixes end with /); a match here is the
# only candidate, so it also stops a wrong guess from the directory rule below
RENAMES = [
    ("sound/usb/line6/", "drivers/staging/line6/"),
    ("drivers/iommu/amd/iommu.c", "drivers/iommu/amd_iommu.c"),
    ("drivers/iommu/intel/iommu.c", "drivers/iommu/intel-iommu.c"),
    ("fs/smb/client/", "fs/cifs/"),
    ("fs/smb/common/", "fs/cifs/"),
    ("fs/smb/server/", "fs/cifsd/"),
    ("fs/autofs/", "fs/autofs4/"),
    ("kernel/time/posix-timers.c", "kernel/posix-timers.c"),
    ("kernel/time/posix-cpu-timers.c", "kernel/posix-cpu-timers.c"),
    ("kernel/time/itimer.c", "kernel/itimer.c"),
    ("drivers/base/firmware_loader/main.c", "drivers/base/firmware_class.c"),
    ("drivers/usb/gadget/udc/core.c", "drivers/usb/gadget/udc-core.c"),
    ("drivers/video/fbdev/core/", "drivers/video/"),
    ("drivers/video/fbdev/", "drivers/video/"),
]


def alias_candidates(p, tree):
    """Older names of `p`: RENAMES, then (only for a source file in a directory
    the tree doesn't have: a moved directory, not a new file next to old ones)
    `p` with one or two consecutive directories left out."""
    for new, old in RENAMES:
        if p == new or (new.endswith("/") and p.startswith(new)):
            yield old + p[len(new):]
            return
    if not p.endswith((".c", ".h", ".S")) or os.path.isdir(os.path.join(tree, os.path.dirname(p))):
        return
    parts = p.split("/")
    for n in (1, 2):
        for i in range(1, len(parts) - n):
            yield "/".join(parts[:i] + parts[i + n:])


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def kernel_version(tree):
    try:
        mk = read(os.path.join(tree, "Makefile"))
    except OSError:
        return None
    v = {k: (re.search(r"^%s\s*=\s*(\S*)" % k, mk, re.M) or [None, ""])[1]
         for k in ("VERSION", "PATCHLEVEL", "SUBLEVEL")}
    return ".".join(x for x in (v["VERSION"], v["PATCHLEVEL"], v["SUBLEVEL"]) if x) or None


class Tree:
    def __init__(self, tree):
        self.tree = os.path.abspath(tree)
        self.roots = {self.tree}     # absolute paths the build used for the tree (e.g. inside a container)
        self.objs = {}               # obj -> {"src": path|None, "deps": set, "members": [objs]}

    def rel(self, p):
        """Tree-relative path, or None for a file outside the tree (toolchain headers)."""
        if p.startswith("/"):
            for r in self.roots:
                if p.startswith(r + "/"):
                    return os.path.normpath(p[len(r) + 1:])
            return None
        p = os.path.normpath(p)
        return None if p.startswith("..") else p

    def scan(self):
        cmds = []
        for d, dirs, files in os.walk(self.tree):
            dirs[:] = [x for x in dirs if x != ".git"]
            for f in files:
                if f.startswith(".") and f.endswith(".cmd"):
                    cmds.append(os.path.join(d, f))
        texts = [read(c) for c in cmds]
        for t in texts:
            for m in re.finditer(r"-include (/\S+)/include/linux/kconfig\.h", t):
                self.roots.add(os.path.normpath(m.group(1)))
        for t in texts:
            self.parse(t)

    def parse(self, t):
        m = re.search(r"^cmd_(\S+) := (.*)$", t, re.M)
        if not m:
            return
        obj, cmd = m.group(1), m.group(2)
        e = self.objs.setdefault(obj, {"src": None, "deps": set(), "members": [], "target": False})
        e["target"] = "-D__KERNEL__" in cmd
        s = re.search(r"^source_\S+ := (\S+)", t, re.M)
        if s:
            e["src"] = self.rel(s.group(1))
        d = re.search(r"^deps_\S+ := \\\n((?:.*\\\n)*.*)", t, re.M)
        if d:
            for line in d.group(1).split("\n"):
                line = line.strip().rstrip("\\").strip()
                if not line or line.startswith("$("):
                    continue
                p = self.rel(line)
                if p:
                    e["deps"].add(p)
        if not s and " -o " in cmd:
            # link of a composite object, built-in.o or module: its member objects
            parts = cmd.split(";")[0].split()
            try:
                out = parts[parts.index("-o") + 1]
            except (ValueError, IndexError):
                out = None
            e["members"] = [self.rel(p) for p in parts if p.endswith(".o") and p != out and self.rel(p)]

    def module_objects(self, ko):
        """Objects linked into module `ko` (tree-relative .ko path)."""
        seen, todo = set(), list(self.objs.get(ko, {}).get("members", []))
        while todo:
            o = todo.pop()
            if o in seen or o.endswith(".mod.o"):
                continue
            seen.add(o)
            todo += self.objs.get(o, {}).get("members", [])
        return seen


def image_modules(rootfs):
    """Basenames of the .ko files under the image's /lib/modules."""
    out = set()
    for _, _, files in os.walk(os.path.join(rootfs, "lib", "modules")):
        out |= {f for f in files if f.endswith(".ko")}
    return out


def main():
    ap = argparse.ArgumentParser(description="Kernel source files compiled into the image (for cvecheck.py).")
    ap.add_argument("tree", help="configured and built kernel tree")
    ap.add_argument("--rootfs", help="extracted image: modules not in its /lib/modules don't count")
    ap.add_argument("--map", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data",
                                                  "kernel-cve-files.json"),
                    help="kernel-cvemap.py output: record which of its paths exist in the tree")
    ap.add_argument("-o", "--output", help="output JSON (default: stdout)")
    args = ap.parse_args()

    t = Tree(args.tree)
    t.scan()
    target = {o: e for o, e in t.objs.items() if e["target"] and e["src"]}
    if not target:
        print("kernel-files: no compiled objects (.cmd files) in %s: not a built kernel tree" % args.tree,
              file=sys.stderr)
        return 1

    dropped, notshipped = set(), []
    if args.rootfs:
        have = image_modules(args.rootfs)
        if not have:
            print("kernel-files: no modules in %s/lib/modules: --rootfs ignored" % args.rootfs, file=sys.stderr)
        else:
            for ko in sorted(o for o in t.objs if o.endswith(".ko")):
                if os.path.basename(ko) not in have:
                    notshipped.append(ko)
                    dropped |= t.module_objects(ko)

    built, headers = set(), set()
    for o, e in target.items():
        if o in dropped:
            continue
        if e["src"].endswith(SRC_EXT):
            built.add(e["src"])
        headers |= {p for p in e["deps"] if p.endswith(".h")}
    headers -= built

    present = None
    aliases = {}
    if args.map and os.path.exists(args.map):
        with open(args.map, encoding="utf-8") as f:
            paths = json.load(f).get("paths", [])
        present = sorted(p for p in paths if os.path.isfile(os.path.join(t.tree, p)))
        have = set(present)
        for p in paths:
            if p not in have:
                a = next((c for c in alias_candidates(p, t.tree) if os.path.isfile(os.path.join(t.tree, c))), None)
                if a:
                    aliases[p] = a

    res = {
        "kernel": kernel_version(t.tree),
        "modules_not_shipped": notshipped,
        "built": sorted(built),
        "headers": sorted(headers),
    }
    if present is not None:
        res["present"] = present
        res["aliases"] = aliases
    text = json.dumps(res, indent=0) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    print("kernel-files: %s: %d source files built, %d headers, %d modules built but not in the image%s"
          % (res["kernel"], len(built), len(headers), len(notshipped),
             ", %d of %d map paths present, %d more under an older name" % (len(present), len(paths), len(aliases))
             if present is not None else ""),
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as ex:
        print("kernel-files: %s" % ex, file=sys.stderr)
        sys.exit(2)
