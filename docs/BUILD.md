# Building the Firmware

## Requirements

- Docker (Docker Desktop on macOS). Tested on an Apple Silicon Mac with Docker 29.9.3.
- About 15 GB of free disk for the source volume plus build output.
- GitHub access to <https://github.com/mbshin/bluecave-asuswrt>.

## Layout

```
bluecave/
├── docker/Dockerfile      Ubuntu 18.04 linux/amd64 build image (i386 libs included)
├── scripts/build.sh       image | clone | build | shell | all
├── src/                   macOS clone of the fork, for reading and editing only (gitignored)
├── out/                   build.log and *.trx output (gitignored)
└── docs/
```

## Quick start

```sh
scripts/build.sh image   # build the Docker image "bluecave-build"
scripts/build.sh clone   # clone the fork into Docker volume "bluecave-src"
scripts/build.sh build   # make bluecave → out/*.trx, log in out/build.log
scripts/build.sh shell   # interactive shell in the build container
```

Environment overrides: `REPO=<git url>`, `BRANCH=<branch>` (default `master`).

### Build image details

- Base `ubuntu:18.04`, `--platform linux/amd64`, i386 multiarch libs (`libc6-i386`, `lib32stdc++6`, `libelf1:i386`, and so on), plus the packages listed in the SWRT README.
- `/bin/sh` → bash, because the asuswrt Makefiles assume bash.
- User `builder` (passwordless sudo). Git identity `builder <builder@localhost>`, `safe.directory '*'`. Without it, `rt_ver_ntools` logs "Please tell me who you are" (that error is ignored, but it may break the version stamp).
- Docker warns `FromPlatformFlagConstDisallowed`. That's harmless.

### Concurrency guard

`scripts/build.sh build` runs the container under the fixed name **`bluecave-builder`** and refuses to start if one is already running. Two `make` processes on the same volume will corrupt the object tree.
Note: `docker ps --filter ancestor=bluecave-build` **misses** containers started before the image was rebuilt (the tag has moved). Use the container name instead.

## GitHub Actions

`.github/workflows/build.yml` builds the firmware on a GitHub-hosted **x86-64** runner, so the toolchain runs natively with no emulation.

- **Manual run:** Actions → *Build firmware* → *Run workflow*. Inputs: `repo` (default `mbshin/bluecave-asuswrt`), `ref` (default `bluecave-ng`), `target` (default `bluecave`). Or from the CLI: `gh workflow run build.yml -R mbshin/bluecave-ng -f ref=bluecave-ng`.
- It also runs automatically when the workflow file or `docker/` changes on `main`.
- **Outputs:** artifact `bluecave-<sha>` (`*.trx`) and `build-log-<sha>`. On failure, the job summary lists the error lines.
- It frees about 30 GB on the runner first. The job timeout is 340 min (the GitHub limit is 360).
- Inputs are format-checked and passed through `env:` (no `${{ }}` inside shell scripts).

## Fast local builds on an x86 box

A LAN x86_64 machine with Docker (here `zeus01`: 20 cores, rootless Docker, SELinux) runs the i386 toolchain natively: **15 min full build, 4–5 min incremental**, against about 40 min on GitHub and much longer under emulation on Apple Silicon.

```sh
# once: tree + image
git clone --depth 1 -b bluecave-ng-ossl35 https://github.com/mbshin/bluecave-asuswrt.git src
docker build -t bluecave-build docker/
# each build (rerun the same command for incremental builds)
docker run -d --name bluecave-builder --user 0 -e HOME=/home/builder -e TAR_OPTIONS=--no-same-owner \
  -w /home/builder --cpu-shares 256 -v $PWD/src:/home/builder/src:Z -v $PWD/out:/out:Z bluecave-build \
  bash -c 'cd src/release/src-lantiq && rm -f .config && nice make -k bluecave > /out/build.log 2>&1'
```

- `:Z` relabels the bind mounts for SELinux.
- **Rootless Docker** maps container root to your user, and the container's `builder` (uid 1000) to an unwritable sub-uid. So run as `--user 0`, and set `TAR_OPTIONS=--no-same-owner` or the kernel-patch tarballs fail with *Cannot change ownership*.
- `rm -f .config` before every rerun: the saved one only contains `export y`, so `make bin` says *bin is not a valid target* and `make bluecave` says *MODEL NAME MISMATCH*.
- `make -k` reports every failing package in one pass.
- The image name keeps the commit the tree was cloned at (`-g<sha>`) even after you copy newer files in. Record the real commit yourself.

### Scripted: `scripts/remote-build.sh`

```sh
scripts/remote-build.sh bluecave-ng3 zeus01            # incremental (warm tree), ~4-5 min
scripts/remote-build.sh bluecave-ng3 zeus01 --full     # fresh tree, ~17 min: use for anything flashed or released
scripts/remote-build.sh <sha> zeus01 --clean curl,zlib # incremental, also rebuild these packages
```

- **Repo cache:** a bare repo on the box (`~/bluecave-build/repo.git`) fetches only the new commit (`--depth 1`); build trees borrow its objects via `alternates`, and it's mounted read-only into the build container so the version stamp's `git` calls work. No multi-GB clone per build.
- **Incremental (default):** reuses `~/bluecave-build/warm`: plain `git checkout` of the new commit (only changed files get new mtimes, so autotools and prebuilt timestamps elsewhere survive), then `git clean -fdx` on every package whose directory changed or whose rule in `router/Makefile` changed (found from the diff's hunk headers), plus `--clean` extras. A checkout conflict falls back to a full build of the warm tree.
- **`--full`:** fresh tree `trees/<sha>`, full build. Use it for any image that gets flashed or released.
- Then extracts the rootfs, runs `elfcheck`, refuses an image whose name doesn't carry the commit, and copies the `.trx`, `build.log`, `check.txt` and `mode` to `out/<host>/<sha>[-inc]/`. Exits non-zero if the build fails or `elfcheck` differs from `out/<host>/base-check.txt`.
- Not used: thor04 (Apple M1). The toolchain is 32-bit x86, which Rosetta can't run, so it would need full QEMU emulation.

### Version label

Builds are named `3.0.0.4_BLUECAVE_NG<n>_R5.2.9_<count>-g<sha>.trx`, and the web UI shows `…BLUECAVE_NG<n>_R5.2.9-g<sha>`. `<n>` is `BLUECAVE_NG_VER` (default per branch: 1 on `bluecave-ng-ossl35`, 2 on `bluecave-ng2`; override with `make bluecave BLUECAVE_NG_VER=<n>`). `RT_FWVER` stays `5.2.9`.

## Releases

GitHub Actions → **Release firmware (draft)** → inputs `ref` (fork branch or **full** 40-char commit SHA; short SHAs can't be fetched and are rejected), `tag` (e.g. `ng2-r5.2.9`), `ng_ver`. It builds, runs `elfcheck` (fails if `libatomic.so.1` is missing) and the 7 QEMU smoke tests from `scripts/qemu-smoke/` (any failure stops the release), and creates a **draft** release with the `.trx`, `SHA256SUMS`, `elfcheck.txt`, `qemu-smoke.txt` and `build.log`. A draft isn't public: review it, then publish it by hand. Release only builds that passed a full trial boot.

## Why the source lives in a Docker volume

macOS APFS is case-insensitive. The Linux 3.10 kernel tree has files whose names differ only by case (`xt_TCPMSS.h` / `xt_tcpmss.h`, 45 paths in total). A clone on macOS silently corrupts them, so **always build from the volume**. Never build from `src/`.

## Toolchain

| Item | Value |
|---|---|
| Location | `release/src-lantiq/tools/toolchain-mips_mips32_gcc-4.8-linaro_uClibc-0.9.33.2` (in the repo) |
| Prefix | `mips-openwrt-linux-uclibc-` |
| Compiler | OpenWrt/Linaro GCC 4.8-2014.04 15.05_ltq, gcc 4.8.3 |
| libc | uClibc 0.9.33.2 |
| Host binaries | 32-bit i386 ELF. They run in the amd64 container under emulation on Apple Silicon |
| Kernel | `release/src-lantiq/linux/linux-3.10.104` |

## Git notes

- `release/src-lantiq/Makefile` is a **symlink** to `../src-rt/Makefile`. Stage `release/src-rt/Makefile` when you change it.
- The macOS clone always shows about 45 modified files (case collisions in the kernel headers, `iptables-1.4.21`, the toolchain). **Never `git add -A` at the repo root.** Stage explicit paths.
- History rewrites (filter-branch, rebase) refuse to run with those "changes" present, so do them in a **bare clone** (`git clone --bare src /tmp/x.git`) and push from there.
- When importing upstream packages, strip test/demo private keys (`git grep -lE 'BEGIN ([A-Z]+ )?PRIVATE KEY'`) or GitHub push protection will block the push.

## Editing workflow

1. Edit in `src/` on macOS, but avoid the case-colliding kernel headers. Or edit inside `scripts/build.sh shell`.
2. Commit and push to a branch on the fork.
3. Run `BRANCH=<branch> scripts/build.sh clone build`.

## Build log

| Date | Commit | Result | Time | Notes |
|---|---|---|---|---|
| 2026-11-27 04:53 | 993adeb (SWRT 5.2.9) | _running_ | | First baseline build. Container `gifted_jepsen`, started before the guard existed. Passed menuconfig, userspace dependency step, kernel headers. Compiling the kernel and modules (`drivers/crypto/lantiq_eip97`, `net/*`) |

### Build notes and incidents

- **"fatal error: wireless.h / busybox autoconf.h: No such file"** early in the log comes from the dependency-scan step. It's harmless and the build continues.
- **"Please tell me who you are" / `rt_ver_ntools Error 1 (ignored)`**: missing git identity. Fixed in the image (it affects the next build).
- **05:15 incident:** a second `build.sh build` was started by mistake while the first was still running. It ran for about 5 seconds and was killed. It may have overwritten a few kernel objects and mixed lines into `out/build.log` (a copy from just before is in `out/build-1-interrupted.log`). **If the first build fails strangely, run `make clean` (or `scripts/build.sh shell` → `cd src/release/src-lantiq && make clean`) and rebuild.**

- **2026-11-28/29 (OpenSSL 3.5):** kconfig silently drops undeclared symbols (`.config: trying to assign nonexistent symbol RTCONFIG_OPENSSL35`) and the build still goes green on 1.0, so grep the log for the package you meant to build. `release/src-lantiq/target.mak` and `Makefile` are symlinks into `src-rt/`; `sed -i` on them fails. Deleting the shim `.so` files while the `libcrypto.so` linker scripts point at them breaks every later link (the `openssl-3.5` rule now restores real symlinks first).
