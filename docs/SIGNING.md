# Signed releases

Each release from the release workflow comes with a signature: `SHA256SUMS.sig` is an **Ed25519** signature over `SHA256SUMS`, and `SHA256SUMS` lists the SHA-256 of the `.trx`. So a good signature plus a matching hash means the image is the one the workflow built and tested.

- **Tool:** plain OpenSSL **3.0 or later**: `pkeyutl -rawin`, which Ed25519 needs, doesn't exist in 1.1.1. Nothing else is needed on current Linux (Ubuntu 22.04+, Debian 12+), in the GitHub runner or on the router, which ships OpenSSL 3.5. On macOS the system `openssl` is LibreSSL 3.3, which can't do Ed25519, so install `openssl@3` with Homebrew.
- **Files:** `keys/release.pub` holds the public key (PEM) and is committed. `SHA256SUMS.sig` holds the raw 64-byte signature and is attached to each release.
- **Private key:** kept in the repository secret `RELEASE_SIGNING_KEY` and in the owner's offline backup. Never commit it.
- **Without the secret** (forks, or before signing is turned on), the workflow still builds. It just doesn't attach a signature and says so in the release notes. If the secret is set but doesn't match `keys/release.pub`, the release fails.

## Verify a release (users)

Download the `.trx`, `SHA256SUMS` and `SHA256SUMS.sig` from the **same** release into one directory. Also download `keys/release.pub` from this repository and compare its fingerprint with the one in the README.

```sh
gh release download <tag> -R mbshin/bluecave-ng -p '*.trx' -p 'SHA256SUMS*'   # or use the release page
curl -fsSLO https://raw.githubusercontent.com/mbshin/bluecave-ng/main/keys/release.pub
```

**Linux** (OpenSSL 3.0+, normally installed already):

```sh
openssl pkeyutl -verify -pubin -inkey release.pub -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
#   -> Signature Verified Successfully
sha256sum -c SHA256SUMS
#   -> 3.0.0.4_…trx: OK
```

**macOS** (`brew install openssl@3` first):

```sh
OSSL=$(brew --prefix openssl@3)/bin/openssl
$OSSL pkeyutl -verify -pubin -inkey release.pub -rawin -in SHA256SUMS -sigfile SHA256SUMS.sig
shasum -a 256 -c SHA256SUMS
```

**Don't flash** unless both checks pass. `Signature Verification Failure` or a hash mismatch means the files are corrupt, come from different releases, or were tampered with.

Fingerprint of the public key (a SHA-256 of its DER form):

```sh
openssl pkey -pubin -in release.pub -outform DER | openssl dgst -sha256
```

**In a checkout of this repository**, one command checks both and finds a suitable `openssl`:

```sh
scripts/verify-release.sh ~/Downloads/ng15/3.0.0.4_…trx     # SHA256SUMS(.sig) next to the .trx
```

`scripts/trial-boot.sh` runs the same check before it contacts the node, and aborts if it fails. To check a download without a router, run `scripts/trial-boot.sh --verify-only image.trx`, which runs the signature, CRC and layout checks. For your own unsigned builds, pass `--unsigned`.

**On the router** (firmware built from source with the signature check, branch `ng15-sign` of the firmware repository, by the release workflow): when *Firmware Upgrade → Check* finds a newer release, it also downloads that release's `SHA256SUMS` and `SHA256SUMS.sig` (verified TLS, 4 KB cap each). It checks the signature against the key compiled into the firmware and prints the result in the release note: signature verified, with the image's SHA-256; **WARNING … did NOT verify**; or not checked. It still only announces the release. The router installs nothing, and you still verify the file you downloaded yourself.

## Turn signing on (owner, once)

Do this on a trusted machine with OpenSSL 3. On macOS, use `OSSL=$(brew --prefix openssl@3)/bin/openssl` and run `$OSSL` wherever these steps say `openssl`.

1. **Create the key pair** outside any repository:
   ```sh
   umask 077; mkdir -p ~/bluecave-release-key && cd ~/bluecave-release-key
   openssl genpkey -algorithm ed25519 -out release.key
   openssl pkey -in release.key -pubout -out release.pub
   ```
2. **Make an offline backup** protected by a passphrase, store it somewhere safe (a password manager or a USB stick), and test that it decrypts:
   ```sh
   openssl pkey -in release.key -aes-256-cbc -out release.key.enc
   openssl pkey -in release.key.enc -noout && echo backup OK
   ```
3. **Add the secret.** Paste the whole unencrypted PEM, including the `BEGIN`/`END` lines:
   ```sh
   gh secret set RELEASE_SIGNING_KEY -R mbshin/bluecave-ng < release.key
   ```
   Or use the web UI: repository **Settings → Secrets and variables → Actions → New repository secret**, with the name `RELEASE_SIGNING_KEY`.
4. **Commit the public key** to `main`. The workflow reads it from the branch it runs on.
   ```sh
   cp ~/bluecave-release-key/release.pub keys/release.pub
   openssl pkey -pubin -in keys/release.pub -outform DER | openssl dgst -sha256   # put this fingerprint in README.md
   git add keys/release.pub README.md && git commit -m "keys: release signing public key" && git push
   ```
5. **Delete the plaintext key** from disk: `rm ~/bluecave-release-key/release.key`. Keep `release.key.enc`.
6. **Test run:** dispatch the release workflow with a throwaway tag. Check that the draft has `SHA256SUMS.sig`, that the log shows `signed out/SHA256SUMS … (verified with release.pub)`, and that the user commands above pass on the downloaded files. Then delete the draft.

From the next build on, the image also carries the key: the workflow derives `BLUECAVE_NG_PUBKEY` from `keys/release.pub` and passes it to `make`. That only takes effect for firmware sources with the NG15 update-check code. Older refs ignore the variable.

**Signing by hand** (for example, to sign an older release after the fact). Decrypt the backup only for the duration:

```sh
gh release download <tag> -R mbshin/bluecave-ng -p SHA256SUMS -D /tmp/rel
RELEASE_SIGNING_KEY="$(openssl pkey -in ~/bluecave-release-key/release.key.enc)" scripts/sign-release.sh /tmp/rel
gh release upload <tag> -R mbshin/bluecave-ng /tmp/rel/SHA256SUMS.sig
```

**Rotating the key** (if it was lost or leaked): create a new pair (steps 1–5), replace the secret and `keys/release.pub`, re-sign the releases you still want to vouch for, and say so in the CHANGELOG. Routers whose firmware has the old key compiled in will report new releases as **not verified** until they're updated. That's intended. If the key leaked, also delete the signatures that the old key made after the leak.

## Limits

- The signature covers what the workflow built from the source ref you gave it. It doesn't vouch for that source, or for the GitHub runner.
- Anyone who can change the repository's secrets or `keys/release.pub` on `main` can sign. Protect the account with 2FA.
- The router's check depends on GitHub, so an attacker who can block it only gets "not checked", never "verified". It never installs anything.
- Before signing was turned on, releases (up to and including ng14) have only `SHA256SUMS`. Sign them by hand as above if you want them verifiable.
