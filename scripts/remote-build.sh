#!/bin/zsh
# Build a firmware commit on a LAN x86_64 box with Docker, then check the image.
#
#   scripts/remote-build.sh <ref> [host=zeus01]
#
# - builds <ref> in a fresh clone (~/bluecave-build/trees/<sha>), so the image
#   name and EXTENDNO carry the real commit and no stale build state leaks in
#   (checking a new commit out over a used tree broke autotools and the
#   lighttpd prebuilts). A full build takes about 15 min.
# - builds with `make -k bluecave` in the bluecave-build image (rootless Docker
#   and SELinux friendly: --user 0, :Z, TAR_OPTIONS=--no-same-owner)
# - extracts the rootfs and runs scripts/elfcheck.py, diffing against
#   out/zeus01/base-check.txt if present
# - copies the .trx, build log and check to out/<host>/<sha>/
#
# Remote layout: ~/bluecave-build/{trees/<sha>,out,docker} (see docs/BUILD.md).
set -eu
HERE=${0:A:h}; ROOT=${HERE:h}
REF=$1; HOST=${2:-zeus01}
# git fetch over https needs a branch or a full SHA; expand short SHAs locally
if [[ $REF =~ '^[0-9a-f]{7,39}$' ]]; then
  REF=$(git -C $ROOT/src rev-parse --verify "$REF^{commit}" 2>/dev/null) || { echo "can't expand short SHA $1 (use a branch or full SHA)"; exit 1; }
fi
REPO=https://github.com/mbshin/bluecave-asuswrt.git

ssh $HOST "mkdir -p ~/bluecave-build/out"
scp -q $ROOT/scripts/elfcheck.py $HOST:bluecave-build/elfcheck.py
rsync -a --delete $ROOT/docker/ $HOST:bluecave-build/docker/

SHA=$(ssh $HOST "set -e; mkdir -p ~/bluecave-build/trees; cd ~/bluecave-build/trees
  rm -rf .new && git init -q .new && cd .new && git remote add origin $REPO
  git fetch -q --depth 1 origin '$REF' && git checkout -q FETCH_HEAD
  sha=\$(git rev-parse --short=10 HEAD); cd .. && rm -rf \$sha && mv .new \$sha && echo \$sha")
echo "building $REF = $SHA on $HOST"

ssh $HOST "set -e; cd ~/bluecave-build
  docker image inspect bluecave-build >/dev/null 2>&1 || docker build -q -t bluecave-build docker/ >/dev/null
  docker rm -f bluecave-builder >/dev/null 2>&1 || true
  rm -f out/*.trx out/build.log
  docker run --rm --name bluecave-builder --user 0 -e HOME=/home/builder -e TAR_OPTIONS=--no-same-owner \
    -w /home/builder --cpu-shares 256 -v \$PWD/trees/$SHA:/home/builder/src:Z -v \$PWD/out:/out:Z bluecave-build \
    bash -c 'cd src/release/src-lantiq && nice make -k bluecave > /out/build.log 2>&1; rc=\$?; echo EXIT=\$rc >> /out/build.log; [ \$rc = 0 ] && find . -maxdepth 3 -name \"3.0.0.4_*.trx\" -exec cp {} /out/ \;; exit 0'
  tail -1 out/build.log"

TRX=$(ssh $HOST "grep -q '^EXIT=0$' ~/bluecave-build/out/build.log && ls ~/bluecave-build/out/3.0.0.4_*.trx 2>/dev/null | head -1" || true)
if [ -z "$TRX" ]; then
  echo "no image built; failures:"; ssh $HOST "grep -nE '\*\*\* \[' ~/bluecave-build/out/build.log | grep -v ignored | head -20"; exit 1
fi

ssh $HOST "set -e; cd ~/bluecave-build
  python3 -c \"import sys; d=open('$TRX','rb').read(); i=d.find(b'hsqs'); open('img.sqfs','wb').write(d[i:])\"
  rm -rf imgroot
  docker run --rm --user 0 -v \$PWD:/w:Z alpine:3.20 sh -c 'apk add -q squashfs-tools >/dev/null && unsquashfs -no-xattrs -d /w/imgroot /w/img.sqfs >/dev/null'
  python3 elfcheck.py imgroot > check.txt"

D=$ROOT/out/$HOST/$SHA; mkdir -p $D
scp -q $HOST:$TRX $HOST:bluecave-build/out/build.log $HOST:bluecave-build/check.txt $D/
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
