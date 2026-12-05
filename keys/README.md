# Release signing key

`release.pub` (not committed yet) will be the **public** Ed25519 key that signs every release's `SHA256SUMS`. The release workflow checks each signature against it, `scripts/verify-release.sh` and `scripts/trial-boot.sh` verify downloads with it, and it's compiled into the firmware so the update check can verify new releases.

Only the public key belongs here. The private key lives in the repository secret `RELEASE_SIGNING_KEY` and in the owner's offline backup, never in this repository.

Creating the key and turning signing on: [docs/SIGNING.md](../docs/SIGNING.md).
