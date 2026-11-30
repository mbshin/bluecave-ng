#!/bin/zsh
# Build a firmware commit on a LAN x86_64 box with Docker, then check the image.
#
#   scripts/remote-build.sh <ref> [host=zeus01]            # incremental (warm tree), a few min
#   scripts/remote-build.sh <ref> [host=zeus01] --full     # fresh tree, full build, ~13 min
#   scripts/remote-build.sh <ref> [host] --clean pkg1,pkg2 # incremental, also rebuild these packages
#
# Use --full for any image that gets flashed or released. Incremental builds are
# for iterating: the tree of the last incremental build (~/bluecave-build/warm)
# gets a plain `git checkout` of the new commit (only files that differ are
# touched, so autotools/prebuilt timestamps elsewhere survive), then every
# package whose directory or build rule in router/Makefile changed is wiped
# (`git clean -fdx` in its dir) and rebuilt. If the checkout conflicts with
# build-modified files, it falls back to a full build of the warm tree.
#
# Source comes from a cached repo on the box (~/bluecave-build/repo.git): each
# build fetches only the new commit, and trees borrow its objects (alternates),
# so there's no multi-GB clone per build.
#
# Builds with `make -k bluecave` in the bluecave-build image (rootless Docker and
# SELinux friendly: --user 0, :Z, TAR_OPTIONS=--no-same-owner), extracts the
# rootfs and runs scripts/elfcheck.py, diffing against out/<host>/base-check.txt.
# Output: out/<host>/<sha>[-inc]/{*.trx,build.log,check.txt,mode}.
set -eu
HERE=${0:A:h}; ROOT=${HERE:h}
REF=$1; shift
HOST=zeus01; FULL=0; CLEAN=""
while [ $# -gt 0 ]; do case $1 in --full) FULL=1;; --clean) CLEAN=$2; shift;; -*) echo "unknown option $1"; exit 1;; *) HOST=$1;; esac; shift; done
# git fetch over https needs a branch or a full SHA; expand short SHAs locally
if [[ $REF =~ '^[0-9a-f]{7,39}$' ]]; then
  REF=$(git -C $ROOT/src rev-parse --verify "$REF^{commit}" 2>/dev/null) || { echo "can't expand short SHA $REF (use a branch or full SHA)"; exit 1; }
fi
[[ $REF =~ '^[A-Za-z0-9_./-]+$' && $CLEAN =~ '^[A-Za-z0-9_.,+-]*$' ]] || { echo "bad ref or --clean list"; exit 1; }
REPO=https://github.com/mbshin/bluecave-asuswrt.git

ssh $HOST "mkdir -p ~/bluecave-build/out ~/bluecave-build/trees"
scp -q $ROOT/scripts/elfcheck.py $HOST:bluecave-build/elfcheck.py
rsync -a --delete $ROOT/docker/ $HOST:bluecave-build/docker/

# 1. fetch the commit into the cache and prepare the tree
PREP=$(ssh $HOST "bash -s -- '$REF' '$FULL' '$CLEAN' '$REPO'" <<'EOS'
set -eu
REF=$1 FULL=$2 CLEAN=$3 REPO=$4
cd ~/bluecave-build
[ -d repo.git ] || git init -q --bare repo.git
git -C repo.git fetch -q --depth 1 "$REPO" "+$REF:refs/build/target" >&2
SHA=$(git -C repo.git rev-parse refs/build/target); S=${SHA:0:10}
git -C repo.git update-ref "refs/build/$S" "$SHA"   # keep it reachable for later diffs
fresh() { # $1 = dir: working tree borrowing repo.git's objects
  rm -rf "$1" && git init -q "$1"
  echo "$HOME/bluecave-build/repo.git/objects" > "$1/.git/objects/info/alternates"
  cp repo.git/shallow "$1/.git/shallow"
  git -C "$1" checkout -q "$SHA" >&2
}
PKGS=""
if [ "$FULL" = 1 ]; then
  T=trees/$S; fresh $T; MODE=full
elif [ ! -d warm/.git ]; then
  T=warm; fresh $T; MODE="full (new warm tree)"
else
  T=warm; OLD=$(git -C warm rev-parse HEAD)
  cat repo.git/shallow warm/.git/shallow 2>/dev/null | sort -u > warm/.git/shallow.new; mv warm/.git/shallow.new warm/.git/shallow
  if [ "$OLD" = "$SHA" ]; then
    MODE="incremental (same commit)"
  elif git -C warm checkout -q "$SHA" 2>/dev/null; then
    # packages whose directory changed
    PKGS=$(git -C warm diff --name-only "$OLD" "$SHA" -- release/src/router/ | awk -F/ 'NF>4{print $4}')
    # packages whose rule in router/Makefile changed (hunk header = enclosing target)
    PKGS="$PKGS $(git -C warm diff -U0 "$OLD" "$SHA" -- release/src/router/Makefile | sed -n 's/^@@ [^@]* @@ \([A-Za-z0-9_.+-]*\)[^:]*:.*/\1/p')"
    MODE="incremental from ${OLD:0:10}"
  else
    fresh $T; MODE="full (checkout conflicted with build files)"
  fi
fi
PKGS=$(echo $PKGS ${CLEAN//,/ } | tr ' ' '\n' | grep -E '^[A-Za-z0-9_.+-]+$' | grep -vxE 'Makefile|shared|rc|httpd|www' | sort -u | tr '\n' ' ' || true)
for p in $PKGS; do if [ -d "$T/release/src/router/$p" ]; then git -C $T clean -q -fdx -- "release/src/router/$p" >&2; fi; done
echo "SHA=$SHA"; echo "TREE=$T"; echo "MODE=$MODE"; echo "WIPED=$PKGS"
EOS
)
SHA=$(echo "$PREP" | sed -n 's/^SHA=//p'); S=${SHA:0:10}
TREE=$(echo "$PREP" | sed -n 's/^TREE=//p'); MODE=$(echo "$PREP" | sed -n 's/^MODE=//p'); WIPED=$(echo "$PREP" | sed -n 's/^WIPED=//p')
[ ${#SHA} = 40 ] || { echo "fetch failed"; exit 1; }
echo "building $REF = $S on $HOST: $MODE"
[ -n "${WIPED// /}" ] && echo "rebuilding packages: $WIPED"

# 2. build (rm .config: a re-run otherwise reads the saved "export y" config and fails)
ssh $HOST "set -e; cd ~/bluecave-build
  docker image inspect bluecave-build >/dev/null 2>&1 || docker build -q -t bluecave-build docker/ >/dev/null
  docker rm -f bluecave-builder >/dev/null 2>&1 || true
  rm -f out/*.trx out/build.log
  docker run --rm --name bluecave-builder --user 0 -e HOME=/home/builder -e TAR_OPTIONS=--no-same-owner \
    -w /home/builder -v \$PWD/$TREE:/home/builder/src:Z -v \$PWD/out:/out:Z -v \$HOME/bluecave-build/repo.git:\$HOME/bluecave-build/repo.git:ro,z bluecave-build \
    bash -c 'cd src/release/src-lantiq && rm -f .config && make -k bluecave > /out/build.log 2>&1; rc=\$?; echo EXIT=\$rc >> /out/build.log; [ \$rc = 0 ] && find . -maxdepth 3 -name \"3.0.0.4_*-g${S:0:7}.trx\" -exec cp {} /out/ \;; exit 0'
  tail -1 out/build.log"

TRX=$(ssh $HOST "grep -q '^EXIT=0$' ~/bluecave-build/out/build.log && ls ~/bluecave-build/out/3.0.0.4_*-g${S:0:7}.trx 2>/dev/null | head -1" || true)
if [ -z "$TRX" ]; then
  echo "no image built; failures:"; ssh $HOST "grep -nE '\*\*\* \[' ~/bluecave-build/out/build.log | grep -v ignored | head -20; tail -2 ~/bluecave-build/out/build.log"; exit 1
fi

# 3. check
ssh $HOST "set -e; cd ~/bluecave-build
  python3 -c \"import sys; d=open('$TRX','rb').read(); i=d.find(b'hsqs'); open('img.sqfs','wb').write(d[i:])\"
  rm -rf imgroot
  docker run --rm --user 0 -v \$PWD:/w:Z alpine:3.20 sh -c 'apk add -q squashfs-tools >/dev/null && unsquashfs -no-xattrs -d /w/imgroot /w/img.sqfs >/dev/null'
  python3 elfcheck.py imgroot > check.txt"

D=$ROOT/out/$HOST/$S; [[ $MODE == full* ]] || D=$D-inc; mkdir -p $D
scp -q $HOST:$TRX $HOST:bluecave-build/out/build.log $HOST:bluecave-build/check.txt $D/
echo "$MODE" > $D/mode
echo "image: $D/${TRX:t}"
shasum -a 256 $D/*.trx
B=$ROOT/out/$HOST/base-check.txt
if [ -f $B ]; then
  if diff <(grep -E '^  ' $B | sort) <(grep -E '^  ' $D/check.txt | sort) >/dev/null; then
    echo "elfcheck: identical to baseline"
  else
    echo "elfcheck: DIFFERS from baseline:"; diff <(grep -E '^  ' $B | sort) <(grep -E '^  ' $D/check.txt | sort) | head -20; exit 2
  fi
fi
